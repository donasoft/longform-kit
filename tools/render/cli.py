#!/usr/bin/env python3
"""longform-kit render: inject style runtime, parallel JPEG frames, ffmpeg mux.

mode=keyframes: 只渲每句口播中点各一帧并拼联系表（快检），不改默认正式渲染。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHROME = "/usr/bin/google-chrome"
# puppeteer-core：输入 puppeteer_path → 环境变量 LONGFORM_PUPPETEER_PATH → 本仓库 node_modules/puppeteer-core
# → 交给 Node 按模块名解析（在仓库目录执行 npm install puppeteer-core 即可）
def resolve_puppeteer(inp: dict) -> str:
    explicit = inp.get("puppeteer_path") or os.environ.get("LONGFORM_PUPPETEER_PATH")
    if explicit:
        return str(explicit)
    local = ROOT / "node_modules" / "puppeteer-core"
    if local.is_dir():
        return str(local)
    return "puppeteer-core"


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


WORKER_JS = r"""
const puppeteer = require(process.env.LFK_PUPPETEER);
const fs = require('fs');
(async () => {
  const [,, htmlPath, outDir, startS, endS, fpsS, qualityS] = process.argv;
  const start = Number(startS), end = Number(endS), fps = Number(fpsS), quality = Number(qualityS||92);
  fs.mkdirSync(outDir, {recursive:true});
  const browser = await puppeteer.launch({
    executablePath: process.env.LFK_CHROME || '/usr/bin/google-chrome',
    headless: 'new',
    args: ['--no-sandbox','--disable-dev-shm-usage','--hide-scrollbars','--force-device-scale-factor=1']
  });
  const page = await browser.newPage();
  const W = Number(process.env.LFK_W||1920), H = Number(process.env.LFK_H||1080);
  await page.setViewport({width:W, height:H, deviceScaleFactor:1});
  // 页面脚本报错（如分镜里重复声明变量）时页面会是空白，必须让渲染失败，不能输出黑屏却报 ok
  const pageErrors = [];
  page.on('pageerror', e => { pageErrors.push(e.message); console.error('ERR:', e.message); });
  await page.goto('file://' + htmlPath, {waitUntil: 'load', timeout: 120000});
  if (pageErrors.length) { console.error('LFK_PAGE_ERROR: ' + pageErrors.join(' | ')); await browser.close(); process.exit(3); }
  if (!(await page.evaluate(() => typeof window.render === 'function'))) {
    console.error('LFK_PAGE_ERROR: window.render is not defined'); await browser.close(); process.exit(3);
  }
  const cdp = await page.createCDPSession();
  await cdp.send('Runtime.evaluate', {expression:'window.ready', awaitPromise:true});
  for (let i = start; i < end; i++) {
    const t = i / fps;
    const rr = await cdp.send('Runtime.evaluate', {expression: 'window.render(' + t + ')'});
    if (rr.exceptionDetails) {
      const msg = (rr.exceptionDetails.exception && rr.exceptionDetails.exception.description) || rr.exceptionDetails.text;
      console.error('LFK_PAGE_ERROR: render(' + t + ') threw: ' + msg); await browser.close(); process.exit(3);
    }
    const shot = await cdp.send('Page.captureScreenshot', {format:'jpeg', quality, fromSurface:true});
    fs.writeFileSync(outDir + '/' + String(i).padStart(5,'0') + '.jpg', Buffer.from(shot.data, 'base64'));
    if ((i - start) % 80 === 0) console.error('worker ' + start + '-' + end + ' @' + i);
  }
  await browser.close();
  console.error('worker done', start, end);
})().catch(e => { console.error(e); process.exit(1); });
"""


KEYFRAME_WORKER_JS = r"""
// 关键帧快检：只渲染给定时间点，每个时间点一张图；可选记录画布绘制包围盒（仅检查用，不改变画面）
const puppeteer = require(process.env.LFK_PUPPETEER);
const fs = require('fs');
(async () => {
  const [,, htmlPath, outDir, jobsPath, qualityS, recorderPath] = process.argv;
  const jobs = JSON.parse(fs.readFileSync(jobsPath, 'utf8'));
  const quality = Number(qualityS || 90);
  fs.mkdirSync(outDir, {recursive:true});
  const browser = await puppeteer.launch({
    executablePath: process.env.LFK_CHROME || '/usr/bin/google-chrome',
    headless: 'new',
    args: ['--no-sandbox','--disable-dev-shm-usage','--hide-scrollbars','--force-device-scale-factor=1']
  });
  const page = await browser.newPage();
  const W = Number(process.env.LFK_W||1920), H = Number(process.env.LFK_H||1080);
  await page.setViewport({width:W, height:H, deviceScaleFactor:1});
  const record = recorderPath && recorderPath !== '-';
  if (record) await page.evaluateOnNewDocument(fs.readFileSync(recorderPath, 'utf8'));
  const pageErrors = [];
  page.on('pageerror', e => { pageErrors.push(e.message); console.error('ERR:', e.message); });
  await page.goto('file://' + htmlPath, {waitUntil: 'load', timeout: 120000});
  if (pageErrors.length) { console.error('LFK_PAGE_ERROR: ' + pageErrors.join(' | ')); await browser.close(); process.exit(3); }
  if (!(await page.evaluate(() => typeof window.render === 'function'))) {
    console.error('LFK_PAGE_ERROR: window.render is not defined'); await browser.close(); process.exit(3);
  }
  const cdp = await page.createCDPSession();
  await cdp.send('Runtime.evaluate', {expression:'window.ready', awaitPromise:true});
  for (const job of jobs) {
    if (record) await page.evaluate(() => window.__lfkRecOn(true));
    const rr = await cdp.send('Runtime.evaluate', {expression: 'window.render(' + Number(job.t) + ')'});
    if (rr.exceptionDetails) {
      const msg = (rr.exceptionDetails.exception && rr.exceptionDetails.exception.description) || rr.exceptionDetails.text;
      console.error('LFK_PAGE_ERROR: render(' + job.t + ') threw: ' + msg); await browser.close(); process.exit(3);
    }
    if (record) {
      const bx = await page.evaluate(() => { window.__lfkRecOn(false); return window.__lfkBoxes; });
      fs.writeFileSync(outDir + '/' + job.name + '.boxes.json', JSON.stringify(bx));
    }
    const shot = await cdp.send('Page.captureScreenshot', {format:'jpeg', quality, fromSurface:true});
    fs.writeFileSync(outDir + '/' + job.name + '.jpg', Buffer.from(shot.data, 'base64'));
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
"""


def load_runtime_scripts(style_id: str, assets_root: Path) -> tuple[str, dict]:
    man = json.loads((assets_root / "manifest.json").read_text(encoding="utf-8"))
    rt = (man.get("runtimes") or {}).get(style_id)
    if not rt:
        raise SystemExit(f"no runtime for style_id={style_id}")
    order = rt["load_order"]
    parts = []
    for rel in order:
        p = assets_root / rel
        if not p.exists():
            # allow paths relative to runtime root
            p = assets_root / rt["root"] / Path(rel).name
            if not p.exists():
                p = assets_root / "runtimes" / style_id / rel
        if not p.exists():
            # try as given under assets
            p = assets_root / rel
        if not p.exists():
            raise SystemExit(f"missing runtime file: {rel}")
        parts.append(f"\n/* ==== {rel} ==== */\n" + p.read_text(encoding="utf-8"))
    # palette
    pal_path = assets_root / "palettes" / f"{style_id}.json"
    palette = {}
    if pal_path.exists():
        pdata = json.loads(pal_path.read_text(encoding="utf-8"))
        palette = pdata.get("palette") or pdata
    return "\n".join(parts), palette


def resolve_runtime_path(assets_root: Path, style_id: str, rel: str) -> Path:
    candidates = [
        assets_root / rel,
        assets_root / "runtimes" / style_id / rel,
        assets_root / "runtimes" / style_id / Path(rel).name,
    ]
    # load-order entries look like "core.js" or "components/foo.js"
    for c in candidates:
        if c.exists():
            return c
    # join under runtime root
    c = assets_root / "runtimes" / style_id / rel
    if c.exists():
        return c
    raise FileNotFoundError(rel)


def resolve_html_lang(inp: dict | None = None) -> str:
    raw = (inp or {}).get("output_lang") or (inp or {}).get("lang") or "zh"
    key = str(raw).strip().lower().replace("-", "_")
    if key in ("en", "en_us", "en_gb", "english"):
        return "en"
    return "zh-CN"


def build_html(scene_dir: Path, timeline: dict, style_id: str, assets_root: Path, width: int, height: int, title: str, brand_js: str | None = None, html_lang: str = "zh-CN") -> Path:
    man = json.loads((assets_root / "manifest.json").read_text(encoding="utf-8"))
    rt = man["runtimes"][style_id]
    order = rt["load_order"]
    chunks = []
    pal_path = assets_root / "palettes" / f"{style_id}.json"
    palette = {}
    if pal_path.exists():
        pdata = json.loads(pal_path.read_text(encoding="utf-8"))
        palette = pdata.get("palette") or {}
    chunks.append("window.LFK = window.LFK || {}; LFK.PALETTE = " + json.dumps(palette, ensure_ascii=False) + ";")
    for rel in order:
        p = resolve_runtime_path(assets_root, style_id, rel)
        chunks.append(p.read_text(encoding="utf-8"))
    scenes = (scene_dir / "scenes.js").read_text(encoding="utf-8")
    scenes = scenes.replace("__TIMELINE__", json.dumps(timeline, ensure_ascii=False))
    chunks.append(scenes)
    if brand_js:
        chunks.append(brand_js)
    body = "\n".join(chunks)
    html = f"""<!doctype html>
<html lang="{html_lang}"><head><meta charset="utf-8"><title>{title}</title>
<style>html,body{{margin:0;background:#000;overflow:hidden}}canvas{{display:block}}</style>
</head><body>
<canvas id="cv" width="{width}" height="{height}"></canvas>
<script>
{body}
</script></body></html>
"""
    out = scene_dir / "index.html"
    out.write_text(html, encoding="utf-8")
    return out


# ---------------- 个人品牌（brand.json，可选） ----------------
DEFAULT_BRAND_PATH = Path.home() / ".config" / "longform-kit" / "brand.json"
BRAND_OVERLAY_JS = Path(__file__).resolve().parent / "brand_overlay.js"
_AVATAR_MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}


def _warn(msg: str) -> None:
    print("[longform-kit brand] " + msg, file=sys.stderr)


def _read_brand_file(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        _warn(f"cannot read brand file {path}: {e}")
        return None
    if not isinstance(data, dict):
        _warn(f"brand file {path} is not a JSON object")
        return None
    data["__dir"] = str(path.parent)
    return data


def resolve_brand(inp: dict) -> tuple[dict | None, Path | None]:
    """返回 (品牌配置, 配置文件所在目录)。未启用时返回 (None, None)，此时渲染与旧版完全一致。

    优先级：brand=false 关闭 > brand 对象 > brand_path > 环境变量 LONGFORM_BRAND_PATH > ~/.config/longform-kit/brand.json。
    自动读取默认文件时，只有 enabled 为 true 才生效；显式传入 brand / brand_path 时，enabled 缺省视为 true。
    """
    b = inp.get("brand", None)
    if b is False:
        return None, None
    if isinstance(b, dict) and b.get("enabled") is False:
        return None, None
    file_cfg: dict | None = None
    explicit = False
    if inp.get("brand_path"):
        explicit = True
        p = Path(str(inp["brand_path"])).expanduser()
        if p.exists():
            file_cfg = _read_brand_file(p)
        else:
            _warn(f"brand_path not found: {p}")
    elif not isinstance(b, dict):
        env = os.environ.get("LONGFORM_BRAND_PATH")
        p = Path(env).expanduser() if env else DEFAULT_BRAND_PATH
        if p.exists():
            file_cfg = _read_brand_file(p)
        elif env:
            _warn(f"LONGFORM_BRAND_PATH not found: {p}")
    if isinstance(b, dict):
        cfg = dict(file_cfg or {})
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k] = {**cfg[k], **v}
            else:
                cfg[k] = v
        if cfg.get("enabled") is False:
            return None, None
    else:
        if file_cfg is None:
            return None, None
        cfg = dict(file_cfg)
        if explicit:
            if cfg.get("enabled") is False:
                return None, None
        elif cfg.get("enabled") is not True:
            return None, None
    base = Path(cfg.pop("__dir", "."))
    return cfg, base


def _avatar_data_uri(cfg: dict, base: Path | None) -> str | None:
    ap = cfg.get("avatar_path")
    if not ap:
        return None
    p = Path(str(ap)).expanduser()
    if not p.is_absolute() and base is not None:
        p = base / p
    if not p.exists():
        _warn(f"avatar not found, using initial badge: {p}")
        return None
    mime = _AVATAR_MIME.get(p.suffix.lower())
    raw = p.read_bytes()
    if mime is None:
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"
        elif raw[:3] == b"\xff\xd8\xff":
            mime = "image/jpeg"
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            mime = "image/webp"
        else:
            _warn(f"avatar is not a supported image, using initial badge: {p}")
            return None
    return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")


def brand_plan(inp: dict, tl: dict) -> dict | None:
    """决定本章是否画开头角标 / 追加结尾品牌落版卡。返回 None 表示不启用品牌。"""
    cfg, base = resolve_brand(inp)
    if cfg is None:
        return None
    kind = str(inp.get("chapter_kind") or "opening")
    ib = cfg.get("intro_badge") if isinstance(cfg.get("intro_badge"), dict) else {}
    oc = cfg.get("outro_card") if isinstance(cfg.get("outro_card"), dict) else {}
    badge = kind == "opening" and ib.get("enabled", True) is not False
    forced = inp.get("outro_card")
    if forced is False:
        outro = False
    elif forced is True:
        outro = oc.get("enabled", True) is not False
    else:
        outro = kind == "closing" and oc.get("enabled", True) is not False
    if not badge and not outro:
        return None
    try:
        dur = float(oc.get("duration_seconds", 4.0))
    except (TypeError, ValueError):
        dur = 4.0
    dur = round(max(1.0, min(10.0, dur)), 3)
    start = float(tl["total"])
    plan = {
        "badge": badge,
        "outro": outro,
        "outro_start": start,
        "outro_duration": dur if outro else 0.0,
        "chapter_kind": kind,
        "js_cfg": {
            "name": cfg.get("name") or "",
            "handle": cfg.get("handle") or "",
            "tagline": cfg.get("tagline") or "",
            "cta": cfg.get("cta") or "",
            "avatar": _avatar_data_uri(cfg, base),
            "intro_badge": {"position": ib.get("position") or "top-right"},
            "badge": badge,
            "outro": outro,
            "outro_start": start,
            "title": tl.get("title") or inp.get("title") or "",
        },
    }
    if outro:
        tl["total"] = round(start + dur, 3)
    return plan


def brand_script(plan: dict | None) -> str | None:
    if not plan:
        return None
    js = BRAND_OVERLAY_JS.read_text(encoding="utf-8")
    return "\n/* ==== brand overlay ==== */\nwindow.__LFK_BRAND__ = " + json.dumps(plan["js_cfg"], ensure_ascii=False) + ";\n" + js


def brand_summary(plan: dict | None) -> dict:
    if not plan:
        return {"enabled": False}
    return {
        "enabled": True,
        "intro_badge": plan["badge"],
        "outro_card": plan["outro"],
        "outro_start": plan["outro_start"] if plan["outro"] else None,
        "outro_duration": plan["outro_duration"],
        "avatar_embedded": bool(plan["js_cfg"].get("avatar")),
    }


def pad_audio_for_outro(audio_path: Path, work: Path, total: float) -> Path:
    """结尾品牌落版卡期间没有旁白：在音频末尾补静音，避免 -shortest 把落版卡截掉。"""
    dst = work / "_lfk_audio_with_outro.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(audio_path), "-af", "apad", "-t", f"{total:.3f}",
         "-c:a", "pcm_s16le", str(dst)],
        check=True,
    )
    return dst


class RenderError(RuntimeError):
    pass


def ffprobe(path: Path) -> dict:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,codec_name",
            "-show_entries", "format=duration,size",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    return json.loads(proc.stdout)


def has_audio(path: Path) -> bool:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return "audio" in proc.stdout



def keyframe_points(tl: dict, mode: str) -> list[dict]:
    """每句口播取中点；mode=midpoints+start 时另取每句开始后 0.12 秒。正文章节另取章节转场卡中点。"""
    pts: list[dict] = []
    intro = float(tl.get("intro_transition") or 0)
    if intro > 0:
        pts.append({"t": round(intro / 2, 3), "label": "intro", "line": None, "text": ""})
    for s in tl.get("sentences", []):
        a, b = float(s["start"]), float(s["end"])
        if mode == "midpoints+start":
            pts.append({"t": round(a + 0.12, 3), "label": f"s{s['line']}_start", "line": s["line"], "text": s.get("text", "")})
        pts.append({"t": round((a + b) / 2, 3), "label": f"s{s['line']}_mid", "line": s["line"], "text": s.get("text", "")})
    return pts


def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    cands = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in cands:
        try:
            return ImageFont.truetype(c, size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_contact_sheet(frames: list[dict], out_path: Path, title: str, cols: int = 4, thumb_w: int = 480) -> Path | None:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    if not frames:
        return None
    first = Image.open(frames[0]["path"])
    thumb_h = int(round(thumb_w * first.height / first.width))
    label_h = 58
    head_h = 44
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w, head_h + rows * (thumb_h + label_h)), "#202020")
    d = ImageDraw.Draw(sheet)
    d.text((12, 8), title, fill="#FFFFFF", font=_font(24, True))
    f1, f2 = _font(20, True), _font(17)
    for i, fr in enumerate(frames):
        x = (i % cols) * thumb_w
        y = head_h + (i // cols) * (thumb_h + label_h)
        im = Image.open(fr["path"]).convert("RGB").resize((thumb_w, thumb_h))
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + thumb_w - 1, y + thumb_h - 1], outline="#666666")
        d.text((x + 8, y + thumb_h + 4), f"{fr['label']}   t={fr['t']:.2f}s", fill="#FFDB26", font=f1)
        txt = fr.get("text") or ""
        if len(txt) > 24:
            txt = txt[:23] + "…"
        d.text((x + 8, y + thumb_h + 31), txt, fill="#DDDDDD", font=f2)
    sheet.save(out_path, quality=88)
    return out_path


def run_keyframes(inp: dict) -> None:
    t0 = time.time()
    scene_dir = Path(inp["scene_dir"])
    timeline_path = Path(inp["timeline_path"])
    if not (scene_dir / "scenes.js").exists():
        json.dump({"ok": False, "failures": ["scene_dir must contain scenes.js"]}, sys.stdout, ensure_ascii=False, indent=2)
        sys.exit(1)
    width = int(inp.get("width", 1920))
    height = int(inp.get("height", 1080))
    style_id = inp.get("style_id") or "desktop-stickman-studio"
    assets_root = Path(inp.get("assets_root") or (ROOT / "assets"))
    chrome = inp.get("chrome_path") or DEFAULT_CHROME
    puppeteer = resolve_puppeteer(inp)
    quality = int(inp.get("jpeg_quality") or 90)
    kf_mode = inp.get("keyframe_points") or "midpoints"
    record = bool(inp.get("record_boxes"))
    if inp.get("out_dir"):
        out_dir = Path(inp["out_dir"])
    elif inp.get("out_path"):
        out_dir = Path(inp["out_path"]).parent / "keyframes"
    else:
        out_dir = scene_dir.parent / "keyframes"
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    if inp.get("title"):
        tl["title"] = inp["title"]
    if "tail_hold_seconds" in inp:
        tl["tail_hold"] = float(inp["tail_hold_seconds"])
        tl["total"] = round(float(tl["narration_end"]) + float(tl["tail_hold"]), 3)
    plan = brand_plan(inp, tl)
    html_path = build_html(scene_dir, tl, style_id, assets_root, width, height, tl.get("title") or inp.get("title") or "", brand_script(plan), html_lang=resolve_html_lang(inp))
    t_html = time.time()

    pts = keyframe_points(tl, kf_mode)
    if inp.get("times"):
        pts = [{"t": round(float(t), 3), "label": f"t{float(t):.2f}", "line": None, "text": ""} for t in inp["times"]]
    if plan and plan["outro"]:
        pts.append({"t": round(plan["outro_start"] + plan["outro_duration"] / 2, 3), "label": "brand_outro", "line": None, "text": "品牌落版卡中点"})
    for i, p in enumerate(pts):
        p["name"] = f"{i:03d}_{p['label']}_{p['t']:.3f}"

    workers = int(inp.get("workers") or max(1, min(4, (os.cpu_count() or 2))))
    workers = max(1, min(workers, len(pts)))
    worker_js = out_dir / "_lfk_keyframe_worker.js"
    worker_js.write_text(KEYFRAME_WORKER_JS, encoding="utf-8")
    recorder = Path(__file__).resolve().parent / "box_recorder.js"
    env = {**os.environ, "LFK_CHROME": chrome, "LFK_PUPPETEER": puppeteer, "LFK_W": str(width), "LFK_H": str(height)}

    chunks = [pts[i::workers] for i in range(workers)]

    def run_worker(chunk):
        jobs = out_dir / f"_jobs_{chunk[0]['name']}.json"
        jobs.write_text(json.dumps([{"t": p["t"], "name": p["name"]} for p in chunk]), encoding="utf-8")
        proc = subprocess.run(
            ["node", str(worker_js), str(html_path), str(frames_dir), str(jobs), str(quality), str(recorder) if record else "-"],
            env=env, capture_output=True, text=True,
        )
        jobs.unlink(missing_ok=True)
        if proc.returncode != 0:
            errs = [ln for ln in (proc.stderr or "").splitlines() if "LFK_PAGE_ERROR" in ln or "ERR:" in ln]
            raise RenderError(errs[0] if errs else f"keyframe worker exited {proc.returncode}: {(proc.stderr or '')[-400:]}")

    errors = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for fut in as_completed([ex.submit(run_worker, c) for c in chunks if c]):
            try:
                fut.result()
            except RenderError as e:
                errors.append(str(e))
    if errors:
        out = {"ok": False, "mode": "keyframes", "failures": ["page script error: " + e for e in dict.fromkeys(errors)]}
        json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
        print(file=sys.stderr)
        sys.exit(3)
    t_frames = time.time()

    frames = []
    missing = []
    for p in pts:
        fp = frames_dir / f"{p['name']}.jpg"
        if not fp.exists():
            missing.append(p["name"])
            continue
        item = {"t": p["t"], "label": p["label"], "line": p["line"], "text": p["text"], "path": str(fp)}
        bp = frames_dir / f"{p['name']}.boxes.json"
        if record and bp.exists():
            item["boxes_path"] = str(bp)
        frames.append(item)
    cols = int(inp.get("sheet_cols") or (4 if width >= height else 6))
    sheet = build_contact_sheet(frames, out_dir / "contact_sheet.jpg", f"{tl.get('title') or ''}  关键帧快检（每句中点）", cols=cols)
    t_end = time.time()
    out = {
        "ok": not missing,
        "mode": "keyframes",
        "out_dir": str(out_dir),
        "contact_sheet": str(sheet) if sheet else None,
        "frames": frames,
        "failures": [f"missing {len(missing)} keyframes: {missing[:5]}"] if missing else [],
        "style_id": style_id,
        "timeline_path": str(timeline_path),
        "chapter_kind": inp.get("chapter_kind", "opening"),
        "brand": brand_summary(plan),
        "timing": {
            "html_sec": round(t_html - t0, 3),
            "frames_sec": round(t_frames - t_html, 3),
            "sheet_sec": round(t_end - t_frames, 3),
            "total_sec": round(t_end - t0, 3),
            "frames": len(frames),
            "workers": workers,
        },
    }
    if sheet is None:
        out["failures"].append("Pillow not available: contact sheet skipped")
    (out_dir / "keyframes_output.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    print(file=sys.stderr)
    sys.exit(0 if not missing else 3)


def main() -> None:
    t0 = time.time()
    inp = load_input()
    if str(inp.get("mode") or "full") == "keyframes":
        run_keyframes(inp)
        return
    scene_dir = Path(inp["scene_dir"])
    timeline_path = Path(inp["timeline_path"])
    audio_path = Path(inp["audio_path"])
    out_path = Path(inp["out_path"])
    review_dir = Path(inp.get("review_dir") or (out_path.parent / "review"))
    width = int(inp.get("width", 1920))
    height = int(inp.get("height", 1080))
    fps = int(inp.get("fps", 30))
    style_id = inp.get("style_id") or "desktop-stickman-studio"
    assets_root = Path(inp.get("assets_root") or (ROOT / "assets"))
    chrome = inp.get("chrome_path") or DEFAULT_CHROME
    puppeteer = resolve_puppeteer(inp)
    workers = int(inp.get("workers") or max(2, min(6, (os.cpu_count() or 4))))
    jpeg_quality = int(inp.get("jpeg_quality") or 92)

    failures: list[str] = []
    if not (scene_dir / "scenes.js").exists():
        json.dump({"ok": False, "failures": ["scene_dir must contain scenes.js"]}, sys.stdout, ensure_ascii=False, indent=2)
        sys.exit(1)

    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    if inp.get("title"):
        tl["title"] = inp["title"]
    if "tail_hold_seconds" in inp:
        tl["tail_hold"] = float(inp["tail_hold_seconds"])
        tl["total"] = round(float(tl["narration_end"]) + float(tl["tail_hold"]), 3)

    work = out_path.parent
    work.mkdir(parents=True, exist_ok=True)
    plan = brand_plan(inp, tl)
    html_path = build_html(scene_dir, tl, style_id, assets_root, width, height, tl.get("title") or inp.get("title") or "", brand_script(plan), html_lang=resolve_html_lang(inp))
    t_html = time.time()

    total = float(tl["total"])
    n_frames = int(round(total * fps))
    frames_root = inp.get("frames_root") or (str(work) if n_frames * 0.00035 > 0.85 else ("/dev/shm" if Path("/dev/shm").exists() else str(work)))
    frames_dir = Path(tempfile.mkdtemp(prefix="lfk-frames-", dir=frames_root))
    worker_js = work / "_lfk_render_worker.js"
    worker_js.write_text(WORKER_JS, encoding="utf-8")

    # split ranges
    ranges = []
    step = (n_frames + workers - 1) // workers
    for w in range(workers):
        a = w * step
        b = min(n_frames, (w + 1) * step)
        if a < b:
            ranges.append((a, b))

    env = {**os.environ, "LFK_CHROME": chrome, "LFK_PUPPETEER": puppeteer, "LFK_W": str(width), "LFK_H": str(height)}

    def run_worker(ab):
        a, b = ab
        proc = subprocess.run(
            ["node", str(worker_js), str(html_path), str(frames_dir), str(a), str(b), str(fps), str(jpeg_quality)],
            env=env, capture_output=True, text=True,
        )
        if proc.stderr:
            sys.stderr.write(proc.stderr)
        if proc.returncode != 0:
            errs = [ln for ln in (proc.stderr or "").splitlines() if "LFK_PAGE_ERROR" in ln or "ERR:" in ln]
            raise RenderError(errs[0] if errs else f"render worker exited {proc.returncode}")
        return ab

    with ThreadPoolExecutor(max_workers=len(ranges)) as ex:
        futs = [ex.submit(run_worker, ab) for ab in ranges]
        render_errors = []
        for fut in as_completed(futs):
            try:
                fut.result()
            except RenderError as e:
                render_errors.append(str(e))
    if render_errors:
        shutil.rmtree(frames_dir, ignore_errors=True)
        out = {"ok": False, "failures": ["page script error: " + e for e in dict.fromkeys(render_errors)], "scene_dir": str(scene_dir)}
        (work / "render_output.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
        print(file=sys.stderr)
        sys.exit(3)
    t_frames = time.time()

    # verify contiguous frames
    missing = [i for i in range(n_frames) if not (frames_dir / f"{i:05d}.jpg").exists()]
    if missing:
        failures.append(f"missing {len(missing)} frames e.g. {missing[:5]}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    mux_audio = audio_path
    if plan and plan["outro"]:
        mux_audio = pad_audio_for_outro(audio_path, work, total)
    # high-quality encode from mjpeg sequence
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(fps), "-i", str(frames_dir / "%05d.jpg"),
            "-i", str(mux_audio),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_path),
        ],
        check=True,
    )
    t_enc = time.time()
    shutil.rmtree(frames_dir, ignore_errors=True)

    info = ffprobe(out_path)
    stream = (info.get("streams") or [{}])[0]
    fmt = info.get("format") or {}
    duration = float(fmt.get("duration") or 0)
    bytes_ = int(fmt.get("size") or out_path.stat().st_size)
    md5 = hashlib.md5(out_path.read_bytes()).hexdigest()
    rate = stream.get("r_frame_rate", "30/1")
    if "/" in rate:
        a, b = rate.split("/", 1)
        fps_out = float(a) / float(b) if float(b) else float(a)
    else:
        fps_out = float(rate)

    review_dir.mkdir(parents=True, exist_ok=True)
    review_frames = []
    times = []
    for s in tl.get("sentences", []):
        times.append((float(s["start"]) + 0.12, f"s{s['line']}_start"))
        times.append(((float(s["start"]) + float(s["end"])) / 2, f"s{s['line']}_mid"))
    times.append((float(tl["narration_end"]) + 0.3, "tail"))
    if plan and plan["outro"]:
        times.append((plan["outro_start"] + plan["outro_duration"] / 2, "brand_outro"))
    for t, label in times:
        ss = max(0.0, t)
        dst = review_dir / f"{label}_{t:.3f}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", str(ss), "-i", str(out_path), "-frames:v", "1", str(dst)],
            check=False,
        )
        if dst.exists():
            review_frames.append({"t": round(t, 3), "path": str(dst), "label": label})

    checks = {
        "resolution_ok": int(stream.get("width", 0)) == width and int(stream.get("height", 0)) == height,
        "has_audio": has_audio(out_path),
        "duration": duration,
        "expected_total": total,
        "duration_close": abs(duration - total) <= 0.35,
    }
    if not checks["resolution_ok"]:
        failures.append(f"resolution {stream.get('width')}x{stream.get('height')} != {width}x{height}")
    if not checks["has_audio"]:
        failures.append("missing audio track")
    if not checks["duration_close"]:
        failures.append(f"duration {duration} vs expected {total}")

    timing = {
        "html_sec": round(t_html - t0, 3),
        "frames_sec": round(t_frames - t_html, 3),
        "encode_sec": round(t_enc - t_frames, 3),
        "total_sec": round(t_enc - t0, 3),
        "workers": len(ranges),
        "frames": n_frames,
        "jpeg_quality": jpeg_quality,
        "sec_per_frame": round((t_frames - t_html) / max(1, n_frames), 4),
    }

    out = {
        "ok": len(failures) == 0,
        "video_path": str(out_path),
        "duration": duration,
        "bytes": bytes_,
        "md5": md5,
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "fps": fps_out,
        "codec": stream.get("codec_name"),
        "review_frames": review_frames,
        "checks": checks,
        "failures": failures,
        "chapter_kind": inp.get("chapter_kind", "opening"),
        "timeline_path": str(timeline_path),
        "style_id": style_id,
        "timing": timing,
    }
    if plan:
        out["brand"] = brand_summary(plan)
    (work / "render_output.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    print(file=sys.stderr)
    sys.exit(0 if out["ok"] else 3)


if __name__ == "__main__":
    main()
