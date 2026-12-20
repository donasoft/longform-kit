#!/usr/bin/env python3
"""longform-kit components lookup — returns real JS paths, signatures, and call snippets."""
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
    by_style = man.get("components_by_style", {})
    ids = by_style.get(style_id) or []
    catalog = {c["id"]: c for c in man.get("components", [])}
    wanted = inp.get("ids")
    query = (inp.get("query") or "").strip().lower()
    include_code = bool(inp.get("include_code", False))

    selected = []
    for cid in ids:
        c = catalog.get(cid)
        if not c:
            continue
        if wanted and cid not in wanted:
            continue
        if query and query not in cid.lower() and query not in (c.get("title_zh") or "").lower() and query not in (c.get("summary") or "").lower():
            continue
        item = dict(c)
        rel = c.get("path")
        if rel:
            meta_p = ROOT / "assets" / rel
            if meta_p.exists():
                detail = json.loads(meta_p.read_text(encoding="utf-8"))
                item["detail"] = detail
                item["exports"] = detail.get("exports") or item.get("exports")
                item["js_path"] = detail.get("js_path") or c.get("js_path")
                item["call_example"] = detail.get("call_example")
        js_rel = item.get("js_path") or c.get("js_path")
        if js_rel:
            js_p = ROOT / "assets" / js_rel
            item["js_abs_path"] = str(js_p)
            item["js_exists"] = js_p.exists()
            if include_code and js_p.exists():
                item["code"] = js_p.read_text(encoding="utf-8")
            elif js_p.exists():
                # short head snippet for discovery
                text = js_p.read_text(encoding="utf-8")
                item["code_snippet"] = text[:1200]
                item["code_lines"] = text.count("\n") + 1
        # strip placeholder hints if any
        if "detail" in item and isinstance(item["detail"], dict):
            item["detail"].pop("draw_hint", None)
        selected.append(item)

    rt = (man.get("runtimes") or {}).get(style_id)
    failures = []
    if wanted:
        missing = [i for i in wanted if i not in {c["id"] for c in selected}]
        if missing:
            failures.append("missing components: " + ", ".join(missing))

    out = {
        "ok": len(failures) == 0,
        "style_id": style_id,
        "runtime": rt,
        "components": selected,
        "failures": failures,
        "usage": {
            "inject": "render/cli.py injects runtime load_order + palette automatically when style_id is set",
            "in_scenes": "Call LFK.<export>(...) or the same names as globals after runtime load",
        },
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    print()
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
