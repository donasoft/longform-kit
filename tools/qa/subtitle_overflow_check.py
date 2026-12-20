#!/usr/bin/env python3
"""Estimate subtitle overflow vs canvas (max TWO lines, ~140px side margin).

Mirrors runtime wrapSubMeasured:
- Chinese: prefer punctuation cuts
- English: never break inside a word; prefer spaces / hyphens
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

W = 1920
SAFE_X = 140
MAX_W = W - SAFE_X * 2
PREFS_ZH = set("，、；：。")
PREFS_EN = set(" -—·")
PREFS = PREFS_ZH | PREFS_EN
WORD_CHAR = re.compile(r"[A-Za-z0-9]")


def adv(ch: str, size: float) -> float:
    o = ord(ch)
    if ch.isspace():
        return size * 0.33
    if o < 128:
        return size * (0.55 if ch.isalnum() else 0.4)
    return size * 0.92


def measure(txt: str, size: float) -> float:
    return sum(adv(ch, size) for ch in txt)


def looks_english(txt: str) -> bool:
    letters = sum(1 for ch in txt if ("A" <= ch <= "Z") or ("a" <= ch <= "z"))
    cjk = sum(1 for ch in txt if ord(ch) >= 0x4E00)
    return letters >= max(8, cjk * 2)


def avoid_mid_word(txt: str, cut: int) -> int:
    """Move cut left so we do not split inside an ASCII word."""
    if cut <= 0 or cut >= len(txt):
        return cut
    c0 = cut
    while c0 > 4 and WORD_CHAR.match(txt[c0 - 1] or "") and WORD_CHAR.match(txt[c0] or ""):
        c0 -= 1
    # Prefer breaking after a space when we backed up into a word
    if c0 > 4 and c0 < cut:
        return c0
    return cut


def split_at_pref(txt: str, max_w: float, size: float) -> list[str]:
    if measure(txt, size) <= max_w:
        return [txt]
    best = -1
    for i, ch in enumerate(txt):
        if ch in PREFS:
            left = txt[: i + 1]
            if measure(left, size) <= max_w:
                best = i
    if best >= 4:
        return [txt[: best + 1], txt[best + 1 :]]
    lo, hi, cut = 1, len(txt) - 1, len(txt) // 2
    while lo <= hi:
        mid = (lo + hi) // 2
        if measure(txt[:mid], size) <= max_w:
            cut = mid
            lo = mid + 1
        else:
            hi = mid - 1
    cut = avoid_mid_word(txt, cut)
    if cut > 4:
        return [txt[:cut], txt[cut:]]
    mid = max(1, len(txt) // 2)
    mid = avoid_mid_word(txt, mid)
    return [txt[:mid], txt[mid:]]


def wrap(txt: str):
    """1 line at 78, else exactly 2 lines, shrink size. Never break mid-word for English."""
    if measure(txt, 78) <= MAX_W:
        return [txt], 78
    for size in [72, 68, 64, 60, 56]:
        # prefer punctuation / space cut where both halves fit
        best = -1
        for i, ch in enumerate(txt):
            if ch in PREFS:
                L, R = txt[: i + 1], txt[i + 1 :]
                if R and measure(L, size) <= MAX_W and measure(R, size) <= MAX_W:
                    # Prefer near middle; for English strongly prefer space cuts
                    score = abs(i - len(txt) / 2)
                    if ch == " ":
                        score -= 3
                    if best < 0 or score < abs(best - len(txt) / 2):
                        best = i
        if best >= 4:
            return [txt[: best + 1].rstrip(), txt[best + 1 :].lstrip()], size
        # binary search cut with mid-word avoidance
        lo, hi, ok = 4, len(txt) - 4, -1
        while lo <= hi:
            mid = (lo + hi) // 2
            m = mid
            for d in range(16):
                if mid - d >= 4 and txt[mid - d] in PREFS:
                    m = mid - d + 1
                    break
                if mid + d < len(txt) - 4 and txt[mid + d] in PREFS:
                    m = mid + d + 1
                    break
            m = avoid_mid_word(txt, m)
            L, R = txt[:m], txt[m:]
            # trim spaces for English line edges
            L2, R2 = L.rstrip(), R.lstrip()
            if not L2 or not R2:
                hi = mid - 1
                continue
            l_ok = measure(L2, size) <= MAX_W
            r_ok = measure(R2, size) <= MAX_W
            if l_ok and r_ok:
                ok = m
                lo = mid + 1
            elif not l_ok:
                hi = mid - 1
            else:
                lo = mid + 1
        if ok > 0:
            L, R = txt[:ok].rstrip(), txt[ok:].lstrip()
            return [L, R], size
    mid = avoid_mid_word(txt, len(txt) // 2)
    return [txt[:mid].rstrip(), txt[mid:].lstrip()], 56


def mid_word_break(parts: list[str], original: str) -> bool:
    """True if a break sits inside an ASCII word (bad for English)."""
    if len(parts) < 2:
        return False
    # Reconstruct cut index in original (approximate via join)
    joined = "".join(parts)
    # Find cut between part0 and part1 in original
    p0 = parts[0].rstrip()
    # locate p0 as prefix ignoring trailing space differences
    idx = -1
    for i in range(len(original)):
        if original[i : i + len(p0)] == p0:
            idx = i + len(p0)
            break
    if idx <= 0 or idx >= len(original):
        return False
    # skip spaces at cut
    while idx < len(original) and original[idx].isspace():
        return False
    left = original[idx - 1] if idx - 1 >= 0 else ""
    right = original[idx] if idx < len(original) else ""
    return bool(WORD_CHAR.match(left) and WORD_CHAR.match(right))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("timeline", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--width", type=int, default=1920, help="canvas width (default 1920)")
    args = ap.parse_args()
    global W, MAX_W
    W = args.width
    MAX_W = W - SAFE_X * 2
    tl = json.loads(args.timeline.read_text(encoding="utf-8"))
    subs = tl.get("subs") or [[s["start"], s["end"], s["text"]] for s in tl.get("sentences", [])]
    bad = []
    rows = []
    for i, item in enumerate(subs):
        if len(item) < 3:
            continue
        a, b, txt = item[0], item[1], str(item[2])
        parts, size = wrap(txt)
        widths = [round(measure(p, size), 1) for p in parts]
        mid_break = mid_word_break(parts, txt) if looks_english(txt) else False
        ok = len(parts) <= 2 and all(w <= MAX_W + 1 for w in widths) and not mid_break
        row = {
            "i": i,
            "t": a,
            "size": size,
            "parts": parts,
            "widths": widths,
            "ok": ok,
            "mid_word_break": mid_break,
            "text": txt,
        }
        rows.append(row)
        if not ok:
            bad.append(row)
    out = {"ok": not bad, "max_w": MAX_W, "checked": len(rows), "failures": bad}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"checked={len(rows)} ok={out['ok']} max_w={MAX_W}")
        for f in bad:
            flag = " MID_WORD" if f.get("mid_word_break") else ""
            print(f"FAIL t={f['t']} size={f['size']} widths={f['widths']}{flag} :: {f['text'][:60]}")
            for p, w in zip(f["parts"], f["widths"]):
                print(f"  [{w}] {p}")
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
