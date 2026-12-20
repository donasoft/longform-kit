#!/usr/bin/env python3
"""longform-kit palette lookup."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = ROOT / "assets" / "manifest.json"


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



def main() -> None:
    inp = load_input()
    style_id = inp["style_id"]
    manifest_path = Path(inp.get("manifest_path") or DEFAULT_MANIFEST)
    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    styles = {s["id"]: s for s in man.get("styles", [])}
    if style_id not in styles:
        json.dump({"ok": False, "failures": [f"unknown style_id: {style_id}"]}, sys.stdout, ensure_ascii=False, indent=2)
        sys.exit(1)
    st = styles[style_id]
    pal_path = st.get("palette_path")
    palette = st.get("palette_values") or {}
    material = st.get("material") or {}
    typography = st.get("typography") or {}
    source = st.get("palette_source") or "manifest"
    if pal_path:
        p = (manifest_path.parent / pal_path).resolve() if not Path(pal_path).is_absolute() else Path(pal_path)
        # palette_path is relative to assets/
        if not p.exists():
            p = ROOT / "assets" / pal_path
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            palette = data.get("palette", data)
            material = data.get("material", material)
            typography = data.get("typography", typography)
            source = data.get("source", source)

    # structured palette if only list
    if isinstance(palette, list):
        keys = ["bg", "accent", "accent2", "cyan", "blue", "fg"]
        palette = {keys[i] if i < len(keys) else f"c{i}": palette[i] for i in range(len(palette))}
        # known mapping for desktop-stickman
        if style_id == "desktop-stickman-studio" and len(palette) >= 6:
            vals = list(palette.values()) if isinstance(palette, dict) else palette
            # re-read list
            raw = json.loads((ROOT / "assets" / "palettes" / f"{style_id}.json").read_text(encoding="utf-8"))
            palette = raw.get("palette", palette)
            material = raw.get("material", material)
            typography = raw.get("typography", typography)
            source = raw.get("source", source)

    out = {
        "ok": True,
        "style_id": style_id,
        "title_zh": st.get("title_zh") or st.get("titleZh"),
        "palette": palette,
        "material": material,
        "typography": typography,
        "source": source,
        "aspect": inp.get("aspect"),
        "failures": [],
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
