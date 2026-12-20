#!/usr/bin/env python3
"""longform-kit TTS: synthesize lines, loudnorm, atempo, trim, concat, pause check, timeline.

Supports Chinese and English via language_type / output_lang (default Chinese).
DashScope qwen3-tts-flash voices such as Cherry, Ethan, Chelsie, Serena work for both.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np

# 密钥文件：输入 key_file → 环境变量 LONGFORM_TTS_KEY_FILE → ~/.config/longform-kit/dashscope_api_key
DEFAULT_KEY = Path.home() / ".config" / "longform-kit" / "dashscope_api_key"
TTS_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
BETWEEN_OK = (0.18, 0.38)  # slightly soft bounds around 0.2–0.35
COMMA_MAX = 0.26


def load_input() -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", "-i", help="JSON file path, raw JSON string, or omit for stdin")
    args = ap.parse_args()
    if not args.input:
        raw = sys.stdin.read()
    else:
        s = args.input.strip()
        if s.startswith("{") or s.startswith("["):
            raw = s
        else:
            raw = Path(s).read_text(encoding="utf-8")
    return json.loads(raw)



def parse_script(path: str) -> tuple[str, list[str]]:
    text = Path(path).read_text(encoding="utf-8")
    lines = []
    title = ""
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            if not title:
                title = re.sub(r"^#+\s*", "", s)
                if "：" in title:
                    title = title.split("：", 1)[-1].strip()
                elif ":" in title:
                    title = title.split(":", 1)[-1].strip()
            continue
        if s.startswith("画面上方"):
            if "：" in s:
                title = s.split("：", 1)[-1].strip()
            elif ":" in s:
                title = s.split(":", 1)[-1].strip()
            continue
        lines.append(s)
    return title, lines


def resolve_language_type(inp: dict) -> str:
    """Map output_lang / lang / language_type to DashScope language_type.
    Defaults to Chinese so existing Chinese flows stay unchanged.
    """
    raw = inp.get("language_type") or inp.get("output_lang") or inp.get("lang") or "zh"
    s = str(raw).strip()
    key = s.lower().replace("-", "_")
    aliases = {
        "zh": "Chinese",
        "zh_cn": "Chinese",
        "cn": "Chinese",
        "chinese": "Chinese",
        "en": "English",
        "en_us": "English",
        "en_gb": "English",
        "english": "English",
        "auto": "Auto",
    }
    if s in ("Chinese", "English", "Auto"):
        return s
    if key in aliases:
        return aliases[key]
    # Pass through unknown values (e.g. future dialect tags) unchanged.
    return s


def synth(
    text: str,
    out_wav: Path,
    key_file: Path,
    voice: str = "Cherry",
    sr: int = 24000,
    language_type: str = "Chinese",
) -> None:
    key = key_file.read_text().strip()
    payload = json.dumps(
        {
            "model": "qwen3-tts-flash",
            "input": {"text": text, "voice": voice, "language_type": language_type},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    last = None
    for _ in range(3):
        try:
            req = urllib.request.Request(
                TTS_URL,
                data=payload,
                method="POST",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            u = d.get("output", {}).get("audio", {}).get("url")
            if not u:
                raise RuntimeError("TTS returned no audio url")
            u = u.replace("http://", "https://")
            tmp = str(out_wav) + ".src"
            with urllib.request.urlopen(u, timeout=120) as r, open(tmp, "wb") as f:
                f.write(r.read())
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", tmp, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
                check=True,
            )
            Path(tmp).unlink(missing_ok=True)
            return
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2)
    raise RuntimeError(f"TTS failed: {last}")


def loudnorm_measure(path: Path) -> dict:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    err = proc.stderr
    start = err.rfind("{")
    end = err.rfind("}")
    if start < 0 or end < 0:
        raise RuntimeError("loudnorm measure failed")
    return json.loads(err[start : end + 1])


def loudnorm_apply(inp: Path, out: Path, measured: dict, target_i: float, tp: float, sr: int) -> None:
    af = (
        f"loudnorm=I={target_i}:TP={tp}:LRA=11:"
        f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true,aresample={sr}"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(inp), "-af", af, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(out)],
        check=True,
    )


def process_line(raw: Path, out_trim: Path, speed: float, target_lufs: float, tp: float, sr: int) -> None:
    n1 = raw.with_name(raw.stem.replace("_raw", "") + "_norm1.wav")
    n2 = raw.with_name(raw.stem.replace("_raw", "") + "_norm.wav")
    fast = raw.with_name(raw.stem.replace("_raw", "") + "_fast.wav")
    m1 = loudnorm_measure(raw)
    loudnorm_apply(raw, n1, m1, target_lufs, tp, sr)
    m2 = loudnorm_measure(n1)
    loudnorm_apply(n1, n2, m2, target_lufs, tp, sr)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(n2), "-af", f"atempo={speed}", "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(fast)],
        check=True,
    )
    # gentle edge trim only (do not eat mid-phrase energy)
    a, asr = read_wav(fast)
    assert asr == sr
    thr = 10 ** (-45 / 20) * 32768  # ~-45 dBFS on int16 peak-ish via abs
    # use RMS windows
    win = max(1, int(0.01 * sr))
    abs_a = np.abs(a.astype(np.float64))
    # leading
    start = 0
    while start + win <= len(a):
        if abs_a[start:start+win].mean() >= thr * 0.15:
            break
        start += win
    # trailing
    end = len(a)
    while end - win >= start:
        if abs_a[end-win:end].mean() >= thr * 0.15:
            break
        end -= win
    # keep a tiny pad
    pad = int(0.01 * sr)
    start = max(0, start - pad)
    end = min(len(a), end + pad)
    if end - start < int(0.2 * sr):
        # fallback: keep almost all of fast audio
        start, end = 0, len(a)
    write_wav(out_trim, a[start:end], sr)


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).copy()
    return a, sr


def write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(audio.astype(np.int16).tobytes())


def rms_db(chunk: np.ndarray) -> float:
    if len(chunk) == 0:
        return -120.0
    x = chunk.astype(np.float64) / 32768.0
    r = np.sqrt(np.mean(x * x) + 1e-12)
    return 20 * np.log10(r)


def find_internal_silences(audio: np.ndarray, sr: int, thr_db: float = -38.0, min_dur: float = 0.08) -> list[tuple[float, float]]:
    win = max(1, int(0.01 * sr))
    silences = []
    i = 0
    n = len(audio)
    while i < n:
        if rms_db(audio[i : i + win]) > thr_db:
            i += win
            continue
        j = i
        while j < n and rms_db(audio[j : j + win]) <= thr_db:
            j += win
        dur = (j - i) / sr
        if dur >= min_dur:
            silences.append((i / sr, j / sr))
        i = j
    return silences


def measure_integrated(path: Path) -> dict:
    m = loudnorm_measure(path)
    return {
        "integrated_lufs": float(m.get("input_i", 0)),
        "true_peak": float(m.get("input_tp", 0)),
    }


def main() -> None:
    inp = load_input()
    out_dir = Path(inp["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    title = inp.get("title") or ""
    if inp.get("lines"):
        lines = [str(x).strip() for x in inp["lines"] if str(x).strip()]
    else:
        t2, lines = parse_script(inp["script_path"])
        if not title:
            title = t2
    if not lines:
        json.dump({"ok": False, "failures": ["no lines"]}, sys.stdout, ensure_ascii=False, indent=2)
        sys.exit(1)

    voice = inp.get("voice", "Cherry")
    language_type = resolve_language_type(inp)
    speed = float(inp.get("speed", 1.1))
    target_lufs = float(inp.get("target_lufs", -16))
    tp = float(inp.get("true_peak", -1.5))
    gap = float(inp.get("gap_seconds", 0.24))
    sr = int(inp.get("sample_rate", 24000))
    key_file = Path(inp.get("key_file") or os.environ.get("LONGFORM_TTS_KEY_FILE") or DEFAULT_KEY).expanduser()
    tail = float(inp.get("tail_hold_seconds", 1.5))

    failures: list[str] = []
    warnings: list[str] = []
    # 多逗号句只提示，不拒绝：已确认的口播稿要逐字配音，不能为了过检查拆句改字幕。
    # 句内停顿是否过长，由合成后的 comma_inside 检查判定。
    for i, text in enumerate(lines, 1):
        if text.count("，") + text.count(",") >= 2:
            warnings.append(f"line {i} has multiple commas; check comma pauses after TTS: {text}")

    concurrency = int(inp.get("concurrency") or 5)

    def _one(i_text):
        i, text = i_text
        raw = audio_dir / f"line{i:02d}_raw.wav"
        trim = audio_dir / f"line{i:02d}_trim.wav"
        synth(text, raw, key_file, voice=voice, sr=sr, language_type=language_type)
        process_line(raw, trim, speed, target_lufs, tp, sr)
        return i

    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as ex:
        futs = [ex.submit(_one, (i, text)) for i, text in enumerate(lines, 1)]
        for fut in as_completed(futs):
            fut.result()

    # concat
    parts = []
    spans = []
    pos = 0
    gap_a = np.zeros(int(round(gap * sr)), dtype=np.int16)
    for i, text in enumerate(lines, 1):
        a, asr = read_wav(audio_dir / f"line{i:02d}_trim.wav")
        if asr != sr:
            failures.append(f"line {i} sample rate {asr} != {sr}")
        spans.append({"line": i, "text": text, "start_sample": pos, "end_sample": pos + len(a), "audio_path": str(audio_dir / f"line{i:02d}_trim.wav")})
        parts.append(a)
        pos += len(a)
        if i < len(lines):
            parts.append(gap_a)
            pos += len(gap_a)
    narr = np.concatenate(parts)
    narration_path = audio_dir / "narration.wav"
    write_wav(narration_path, narr, sr)

    for s in spans:
        s["start"] = round(s["start_sample"] / sr, 3)
        s["end"] = round(s["end_sample"] / sr, 3)
        s["dur"] = round(s["end"] - s["start"], 3)

    narration_end = round(len(narr) / sr, 3)
    total = round(narration_end + tail, 3)

    # loudnorm narration alone to target LUFS, then append silent tail (silence must not pull LUFS down)
    narr_path_tmp = audio_dir / "narration_pre_norm.wav"
    write_wav(narr_path_tmp, narr, sr)
    # two-pass loudnorm into narration.wav
    m1 = loudnorm_measure(narr_path_tmp)
    narr_n1 = audio_dir / "narration_norm1.wav"
    loudnorm_apply(narr_path_tmp, narr_n1, m1, target_lufs, tp, sr)
    m2 = loudnorm_measure(narr_n1)
    loudnorm_apply(narr_n1, narration_path, m2, target_lufs, tp, sr)
    narr, _ = read_wav(narration_path)
    # refresh spans? sample lengths unchanged by loudnorm linear
    mix = np.concatenate([narr, np.zeros(int(round(tail * sr)), dtype=np.int16)])
    final_mix_path = audio_dir / "final_mix.wav"
    write_wav(final_mix_path, mix, sr)

    # pause checks
    pauses = []
    for i in range(len(spans) - 1):
        a, b = spans[i], spans[i + 1]
        dur = round(b["start"] - a["end"], 3)
        ok = BETWEEN_OK[0] <= dur <= BETWEEN_OK[1]
        pauses.append({
            "kind": "between_sentences",
            "line": a["line"],
            "start": a["end"],
            "end": b["start"],
            "dur": dur,
            "ok": ok,
            "note": "" if ok else f"between-sentence pause {dur}s outside ~{BETWEEN_OK[0]}-{BETWEEN_OK[1]}s",
        })
        if not ok:
            failures.append(pauses[-1]["note"])

    for s in spans:
        a, _ = read_wav(Path(s["audio_path"]))
        # skip edge silences already trimmed; look for internal
        for st, en in find_internal_silences(a, sr):
            dur = round(en - st, 3)
            # only flag if the text has a comma and silence is long
            has_comma = ("，" in s["text"]) or ("," in s["text"])
            if not has_comma:
                continue
            ok = dur <= COMMA_MAX
            pauses.append({
                "kind": "comma_inside",
                "line": s["line"],
                "start": round(s["start"] + st, 3),
                "end": round(s["start"] + en, 3),
                "dur": dur,
                "ok": ok,
                "note": "" if ok else f"line {s['line']} comma pause {dur}s > {COMMA_MAX}s",
            })
            if not ok:
                failures.append(pauses[-1]["note"])

    loudness = measure_integrated(narration_path)
    loudness_final = measure_integrated(final_mix_path)
    loudness["final_mix_integrated_lufs"] = loudness_final["integrated_lufs"]
    loudness["final_mix_true_peak"] = loudness_final["true_peak"]
    if not (target_lufs - 1.0 <= loudness["integrated_lufs"] <= target_lufs + 1.0):
        failures.append(f"loudness {loudness['integrated_lufs']} LUFS outside {target_lufs}±1")

    # timeline compatible with v3 scenes
    subs = []
    for i, s in enumerate(spans):
        start = s["start"]
        end = spans[i + 1]["start"] if i + 1 < len(spans) else total
        subs.append([start, end, s["text"]])

    timeline = {
        "title": title,
        "sentences": [{"line": s["line"], "text": s["text"], "start": s["start"], "end": s["end"], "dur": s["dur"]} for s in spans],
        "narration_end": narration_end,
        "tail_hold": tail,
        "subs": subs,
        "total": total,
    }
    timeline_path = out_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")

    out = {
        "ok": len(failures) == 0,
        "language_type": language_type,
        "voice": voice,
        "lines": [
            {
                "line": s["line"],
                "text": s["text"],
                "audio_path": s["audio_path"],
                "start": s["start"],
                "end": s["end"],
                "dur": s["dur"],
            }
            for s in spans
        ],
        "narration_path": str(narration_path),
        "final_mix_path": str(final_mix_path),
        "timeline_path": str(timeline_path),
        "loudness": loudness,
        "pauses": pauses,
        "failures": failures,
        "warnings": warnings,
        "narration_end": narration_end,
        "total": total,
        "title": title,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    print(file=sys.stderr)
    sys.exit(0 if out["ok"] else 3)


if __name__ == "__main__":
    main()
