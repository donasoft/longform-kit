#!/usr/bin/env python3
"""longform-kit 镜头检查：空镜头 / 过空镜头 + 文字重叠 / 越界 + 相邻句画面几乎不变，只出「待复核」提示。

输入三选一：
  --video 成片.mp4 --timeline timeline.json           从成片按每句中点抽帧（做空镜头和相邻句相似度检查）
  --keyframes 目录                                    读 render/cli.py mode=keyframes 的输出目录
  --scene-dir src --timeline timeline.json            现场渲每句中点关键帧并记录画布包围盒（可做重叠/越界检查）

结果是 warnings 列表和标注图；除输入文件缺失或损坏外，进程总是以 0 退出。
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
RENDER_CLI = HERE.parent / "render" / "cli.py"

DEFAULTS = {
    # 主体区域（标题带与字幕带之间）里，与局部背景颜色差超过 edge_diff 的像素占比
    "blank_below": 0.0115,   # 低于此值：接近空白
    "sparse_below": 0.0146,  # 低于此值：内容很少（例如只有一行小字）
    "edge_diff": 40,
    "bg_window": 41,
    # 包围盒判定
    "min_alpha": 0.35,
    "text_overlap_ratio": 0.12,     # 交集面积 / 较小文字面积
    "text_overlap_min_px": 4,       # 交集在两个方向上至少这么宽，避免只是贴边
    "outside_card_px": 6,           # 文字伸出所属卡片超过这么多像素
    "outside_card_ratio": 0.10,     # 或伸出部分面积占文字面积的比例
    "container_min_area": 0.012,    # 卡片：填充面积至少占画布比例
    "opaque_alpha": 0.9,            # 之后绘制的填充达到这个不透明度才视为能遮住先前元素
    # 相邻句关键帧相似度（只看标题带与字幕带之间的主体区域）
    "similar_width": 480,           # 先缩到这个宽度再比较，抹平压缩噪声和 1 px 抖动
    "similar_grid": [8, 16],        # 主体区域分成 8 行 × 16 列
    "similar_block_diff": 4,        # 一个格子内灰度平均绝对差超过此值，算这个格子「变了」
    "similar_max_blocks": 3,        # 变了的格子 ≤ 3（128 格的约 2%）：相邻两句主体画面几乎不变
}


def die(msg: str, code: int = 2) -> None:
    json.dump({"ok": False, "failures": [msg]}, sys.stdout, ensure_ascii=False, indent=2)
    print(file=sys.stderr)
    sys.exit(code)


def font(size: int):
    for c in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(c, size)
        except Exception:
            pass
    return ImageFont.load_default()


# ---------------------------------------------------------------- frames

def video_frame(video: Path, t: float) -> Image.Image:
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video), "-frames:v", "1",
         "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True,
    )
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"cannot decode frame at {t}s from {video}")
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def sample_points(tl: dict, include_intro: bool) -> list[dict]:
    pts = []
    intro = float(tl.get("intro_transition") or 0)
    if include_intro and intro > 0:
        pts.append({"t": round(intro / 2, 3), "label": "intro", "line": None, "text": ""})
    for s in tl.get("sentences", []):
        pts.append({"t": round((float(s["start"]) + float(s["end"])) / 2, 3), "label": f"s{s['line']}_mid",
                    "line": s["line"], "text": s.get("text", "")})
    return pts


# ---------------------------------------------------------------- emptiness

def box_mean(a: np.ndarray, win: int) -> np.ndarray:
    """Mean over a win×win window (edges clamped), via summed-area table."""
    r = win // 2
    pad = np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge")
    ii = pad.cumsum(0).cumsum(1)
    h, w = a.shape
    y0 = np.arange(h)[:, None]
    x0 = np.arange(w)[None, :]
    y1 = y0 + win
    x1 = x0 + win
    s = ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]
    return s / float(win * win)


def content_metrics(img: Image.Image, safe_top: float, safe_bottom: float, cfg: dict) -> dict:
    """主体区域的边缘密度：灰度中央差分梯度 > edge_diff 的像素占比。
    纸纹、卡片底色、暗角这类平缓变化不算内容；文字、线条、图形轮廓算内容。"""
    arr = np.asarray(img).astype(np.float32)
    H, W = arr.shape[:2]
    top = int(round(H * safe_top))
    bot = int(round(H * safe_bottom))
    g = arr[top:bot].mean(axis=2)
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    mask = np.hypot(gx, gy) > float(cfg["edge_diff"])
    ratio = float(mask.mean())
    gh, gw = 8, 16
    th, tw = max(1, mask.shape[0] // gh), max(1, mask.shape[1] // gw)
    tiles = 0
    for i in range(gh):
        for j in range(gw):
            if mask[i * th:(i + 1) * th, j * tw:(j + 1) * tw].mean() > 0.004:
                tiles += 1
    return {"content_ratio": round(ratio, 4), "tiles_with_content": tiles, "body_top": top, "body_bottom": bot}


# ---------------------------------------------------------------- boxes

def area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def inter(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def center(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def inside(b, pt):
    return b[0] <= pt[0] <= b[2] and b[1] <= pt[1] <= b[3]


def box_issues(boxes: list[dict], W: int, H: int, safe_top: float, safe_bottom: float, cfg: dict) -> list[dict]:
    canvas = float(W * H)
    top_px, bot_px = H * safe_top, H * safe_bottom
    # 按绘制顺序保留；后面画的不透明填充若完全盖住先前的元素，先前元素视为被遮住、不参与判断
    seq = []
    for idx, b in enumerate(boxes):
        a2 = b.get("a2", b.get("alpha", 1))
        if a2 < cfg["min_alpha"]:
            continue
        if area(b["box"]) > 0.90 * canvas:
            continue
        seq.append(dict(b, order=idx))
    opaque_covers = [(idx, b["box"]) for idx, b in enumerate(boxes)
                     if b["kind"] in ("fill", "fillRect") and b.get("a2", b.get("alpha", 1)) >= cfg["opaque_alpha"]
                     and isinstance(b.get("color"), str) and b.get("color") != "gradient"]
    items = []
    for b in seq:
        hidden = False
        for order, cb in opaque_covers:
            if order <= b["order"]:
                continue
            if cb[0] <= b["box"][0] + 1 and cb[1] <= b["box"][1] + 1 and cb[2] >= b["box"][2] - 1 and cb[3] >= b["box"][3] - 1:
                hidden = True
                break
        if not hidden:
            items.append(b)
    in_body = lambda b: top_px - 10 <= center(b["box"])[1] <= bot_px + 10
    texts = [b for b in items if b["kind"] == "text" and in_body(b)]
    fills = [b for b in items if b["kind"] in ("fill", "fillRect")]
    issues: list[dict] = []

    # 1) 文字互相重叠
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            A, B = texts[i], texts[j]
            if A.get("text") == B.get("text") and max(abs(x - y) for x, y in zip(A["box"], B["box"])) <= 2:
                continue  # 同一文字在同一位置重复绘制
            ib = inter(A["box"], B["box"])
            iw, ih = ib[2] - ib[0], ib[3] - ib[1]
            if iw < cfg["text_overlap_min_px"] or ih < cfg["text_overlap_min_px"]:
                continue
            small = min(area(A["box"]), area(B["box"]))
            if small <= 0:
                continue
            r = area(ib) / small
            if r >= cfg["text_overlap_ratio"]:
                issues.append({"type": "text_overlap", "texts": [A.get("text"), B.get("text")],
                               "ratio": round(r, 3), "boxes": [A["box"], B["box"]]})

    # 2) 文字超出所属卡片：所属卡片 = 包住文字中心、面积最小的较大填充形状（或药丸底）
    containers = [s for s in fills if cfg["container_min_area"] * canvas <= area(s["box"]) <= 0.90 * canvas]
    for t in texts:
        tc = center(t["box"])
        owners = [cnd for cnd in containers if inside(cnd["box"], tc)]
        if not owners:
            owners = [s for s in fills if inside(s["box"], tc)
                      and area(s["box"]) < cfg["container_min_area"] * canvas
                      and area(s["box"]) >= area(t["box"]) * 1.05
                      and (s["box"][2] - s["box"][0]) >= (t["box"][2] - t["box"][0])]
        if not owners:
            continue
        owner = min(owners, key=lambda c: area(c["box"]))
        ob, tb = owner["box"], t["box"]
        over = {"left": ob[0] - tb[0], "top": ob[1] - tb[1], "right": tb[2] - ob[2], "bottom": tb[3] - ob[3]}
        sides = {k: round(v, 1) for k, v in over.items() if v > 0}
        if not sides:
            continue
        outside = area(tb) - area(inter(tb, ob))
        frac = outside / max(1.0, area(tb))
        if max(sides.values()) >= cfg["outside_card_px"] or frac >= cfg["outside_card_ratio"]:
            issues.append({"type": "text_outside_card", "text": t.get("text"), "sides": sides,
                           "outside_ratio": round(frac, 3), "text_box": tb, "card": ob})
    return issues


# ---------------------------------------------------------------- adjacent similarity

def body_gray(path: str, safe_top: float, safe_bottom: float, cfg: dict) -> np.ndarray:
    W = int(cfg["similar_width"])
    im = Image.open(path).convert("L")
    H = int(round(im.height * W / im.width))
    a = np.asarray(im.resize((W, H), Image.BILINEAR)).astype(np.float32)
    return a[int(round(H * safe_top)):int(round(H * safe_bottom))]


def similarity(A: np.ndarray, B: np.ndarray, cfg: dict) -> dict:
    """相邻两帧主体区域：变了的格子数、整体平均绝对差、明显变化的像素占比。"""
    diff = np.abs(A - B)
    h, w = diff.shape
    gh, gw = cfg["similar_grid"]
    th, tw = max(1, h // gh), max(1, w // gw)
    blocks = 0
    for i in range(gh):
        for j in range(gw):
            if diff[i * th:(i + 1) * th, j * tw:(j + 1) * tw].mean() > float(cfg["similar_block_diff"]):
                blocks += 1
    return {"changed_blocks": int(blocks), "grid_blocks": int(gh * gw),
            "mean_abs_diff": round(float(diff.mean()), 2),
            "changed_pixel_ratio": round(float((diff > 30).mean()), 4)}


def sentence_spans(tl: dict | None) -> dict:
    spans = {}
    if tl:
        for s in tl.get("sentences", []):
            spans[s["line"]] = (float(s["start"]), float(s["end"]))
    return spans


def similar_runs(frames: list[dict], spans: dict, safe_top: float, safe_bottom: float, cfg: dict) -> tuple[list[dict], list[dict]]:
    """比较相邻两句的中点关键帧（跳过章节转场卡 intro 和 *_start 帧）。
    连续几对都几乎不变时合成一段，一段出一条提示。"""
    mids = [f for f in frames if f.get("line") is not None and str(f.get("label", "")).endswith("_mid")]
    if not mids:  # 兼容没有 _mid 后缀的输入：每句只取第一帧
        seen = set()
        for f in frames:
            if f.get("line") is not None and f["line"] not in seen:
                seen.add(f["line"])
                mids.append(f)
    mids.sort(key=lambda f: float(f["t"]))
    grays = [body_gray(f["path"], safe_top, safe_bottom, cfg) for f in mids]
    pairs = []
    for i in range(1, len(mids)):
        m = similarity(grays[i - 1], grays[i], cfg)
        pairs.append({"from": mids[i - 1]["label"], "to": mids[i]["label"], **m,
                      "similar": m["changed_blocks"] <= int(cfg["similar_max_blocks"]), "_i": i})
    runs, cur = [], None
    for p in pairs:
        if p["similar"]:
            cur = [p] if cur is None else cur + [p]
        elif cur is not None:
            runs.append(cur)
            cur = None
    if cur is not None:
        runs.append(cur)
    out = []
    for run in runs:
        group = mids[run[0]["_i"] - 1: run[-1]["_i"] + 1]
        first, last = group[0], group[-1]
        if first["line"] in spans and last["line"] in spans:
            t0, t1 = spans[first["line"]][0], spans[last["line"]][1]
            basis = "首句开始到末句结束"
        else:  # 没有时间轴时，用首句中点到末句中点，略短于实际停留
            t0, t1 = float(first["t"]), float(last["t"])
            basis = "首句中点到末句中点（估算）"
        lines = [f["line"] for f in group]
        rng = f"第 {lines[0]}–{lines[-1]} 句" if len(lines) > 2 else f"第 {lines[0]}、{lines[-1]} 句"
        out.append({
            "type": "similar_adjacent", "type_label": "相邻句画面几乎不变",
            "lines": lines,
            "labels": [f["label"] for f in group],
            "sentences": [f.get("text", "") for f in group],
            "span_start": round(t0, 3), "span_end": round(t1, 3), "span_seconds": round(t1 - t0, 2),
            "span_basis": basis,
            "detail": f"{rng}主体画面几乎不变，约 {round(t1 - t0, 1)} 秒",
            "pairs": [{k: v for k, v in p.items() if k != "_i"} for p in run],
            "frames": [f["path"] for f in group],
            "line": first["line"], "t": first["t"],
        })
    for p in pairs:
        p.pop("_i", None)
    return out, pairs


def pair_strip(run: dict, out: Path) -> None:
    ims = [Image.open(p).convert("RGB") for p in run["frames"]]
    tw = 640
    th = int(round(tw * ims[0].height / ims[0].width))
    cols = min(3, len(ims))
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * tw, rows * (th + 26)), "white")
    d = ImageDraw.Draw(sh)
    for i, (im, lab) in enumerate(zip(ims, run["labels"])):
        x, y = (i % cols) * tw, (i // cols) * (th + 26)
        sh.paste(im.resize((tw, th)), (x, y + 26))
        d.text((x + 4, y + 3), lab, fill="black", font=font(18))
    d.rectangle([0, 26, sh.width - 1, sh.height - 1], outline="#E02020", width=4)
    sh.save(out, quality=85)


# ---------------------------------------------------------------- annotation

def annotate(img: Image.Image, metrics: dict, warns: list[dict], label: str) -> Image.Image:
    im = img.convert("RGB").copy()
    d = ImageDraw.Draw(im)
    W, H = im.size
    top, bot = metrics["body_top"], metrics["body_bottom"]
    d.rectangle([0, top, W - 1, bot], outline="#00A0FF", width=3)
    colors = {"blank": "#E02020", "sparse": "#FF8C00", "text_overlap": "#E02020", "text_outside_card": "#C000C0"}
    for w in warns:
        col = colors.get(w["type"], "#E02020")
        for b in w.get("boxes", []) + ([w["text_box"], w["card"]] if "text_box" in w else []):
            d.rectangle(b, outline=col, width=4)
    if warns:
        txt = "待复核: " + "，".join(sorted({w["type_label"] for w in warns}))
        f = font(34)
        tw = d.textlength(txt, font=f)
        d.rectangle([W - tw - 40, top + 10, W - 10, top + 58], fill="#FFFFFF", outline="#E02020", width=3)
        d.text((W - tw - 25, top + 14), txt, fill="#C00000", font=f)
    return im


def sheet(paths: list[tuple[Path, str]], out: Path, cols: int = 3) -> None:
    if not paths:
        return
    tw = 640
    ims = [Image.open(p).convert("RGB") for p, _ in paths]
    th = int(round(tw * ims[0].height / ims[0].width))
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * tw, rows * (th + 26)), "white")
    d = ImageDraw.Draw(sh)
    for i, (im, (_, lab)) in enumerate(zip(ims, paths)):
        x, y = (i % cols) * tw, (i // cols) * (th + 26)
        sh.paste(im.resize((tw, th)), (x, y + 26))
        d.text((x + 4, y + 3), lab, fill="black", font=font(18))
    sh.save(out, quality=85)


# ---------------------------------------------------------------- main

def main() -> None:
    t0 = time.time()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video")
    ap.add_argument("--timeline")
    ap.add_argument("--keyframes", help="render/cli.py mode=keyframes 的输出目录")
    ap.add_argument("--scene-dir")
    ap.add_argument("--style-id", default="vox-halftone")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--safe-top", type=float, help="标题带下沿，占高度比例；默认横屏 212/1080")
    ap.add_argument("--safe-bottom", type=float, help="字幕带上沿，占高度比例；默认横屏 852/1080")
    ap.add_argument("--blank-below", type=float)
    ap.add_argument("--sparse-below", type=float)
    ap.add_argument("--no-intro", action="store_true", help="不检查章节转场卡中点")
    ap.add_argument("--config", help="覆盖阈值的 JSON")
    ap.add_argument("--similar-max-blocks", type=int, help="相邻句相似度：变了的格子数不超过此值即提示，默认 3")
    ap.add_argument("--no-similar", action="store_true", help="不做相邻句关键帧相似度检查")
    a = ap.parse_args()

    cfg = dict(DEFAULTS)
    if a.config:
        cfg.update(json.loads(Path(a.config).read_text(encoding="utf-8")))
    if a.blank_below is not None:
        cfg["blank_below"] = a.blank_below
    if a.sparse_below is not None:
        cfg["sparse_below"] = a.sparse_below
    if a.similar_max_blocks is not None:
        cfg["similar_max_blocks"] = a.similar_max_blocks

    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[dict] = []
    boxes_available = False
    source = {}
    notes: list[str] = []
    tl_for_spans: dict | None = None

    try:
        if a.keyframes:
            kd = Path(a.keyframes)
            meta = json.loads((kd / "keyframes_output.json").read_text(encoding="utf-8"))
            tl_path = a.timeline or meta.get("timeline_path")
            if tl_path and Path(tl_path).is_file():
                tl_for_spans = json.loads(Path(tl_path).read_text(encoding="utf-8"))
            for fr in meta["frames"]:
                frames.append(dict(fr))
            source = {"keyframes": str(kd)}
        elif a.scene_dir:
            if not a.timeline:
                die("--scene-dir 需要 --timeline")
            kd = out_dir / "keyframes"
            inp = {"mode": "keyframes", "record_boxes": True, "scene_dir": str(Path(a.scene_dir).resolve()),
                   "timeline_path": str(Path(a.timeline).resolve()), "style_id": a.style_id,
                   "out_dir": str(kd.resolve()), "workers": a.workers}
            if a.width:
                inp["width"] = a.width
            if a.height:
                inp["height"] = a.height
            p = subprocess.run([sys.executable, str(RENDER_CLI), "--input", json.dumps(inp)], capture_output=True, text=True)
            if p.returncode != 0:
                die(f"关键帧渲染失败: {(p.stdout or p.stderr)[-600:]}", 3)
            meta = json.loads((kd / "keyframes_output.json").read_text(encoding="utf-8"))
            frames = [dict(fr) for fr in meta["frames"]]
            source = {"scene_dir": a.scene_dir, "timeline": a.timeline}
            tl_for_spans = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        elif a.video:
            if not a.timeline:
                die("--video 需要 --timeline")
            video = Path(a.video)
            if not video.is_file():
                die(f"找不到视频 {video}")
            tl = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
            fdir = out_dir / "frames"
            fdir.mkdir(exist_ok=True)
            for i, pt in enumerate(sample_points(tl, not a.no_intro)):
                im = video_frame(video, pt["t"])
                fp = fdir / f"{i:03d}_{pt['label']}_{pt['t']:.3f}.jpg"
                im.save(fp, quality=92)
                frames.append({**pt, "path": str(fp)})
            source = {"video": str(video), "timeline": a.timeline}
            tl_for_spans = tl
        else:
            die("需要 --video、--keyframes 或 --scene-dir 之一")
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        die(f"输入文件缺失或损坏: {e}")

    if a.no_intro:
        frames = [f for f in frames if f.get("label") != "intro"]
    if not frames:
        die("没有可检查的帧")

    boxes_available = all(f.get("boxes_path") and Path(f["boxes_path"]).exists() for f in frames)
    if not boxes_available:
        notes.append("没有画布包围盒：重叠/越界检查未执行。成片 mp4 里没有绘制信息；"
                     "请用 --scene-dir + --timeline，或 render/cli.py mode=keyframes 且 record_boxes=true 生成。")

    results = []
    warnings = []
    ann_dir = out_dir / "annotated"
    ann_dir.mkdir(exist_ok=True)
    flagged_imgs: list[tuple[Path, str]] = []
    for f in frames:
        img = Image.open(f["path"]).convert("RGB")
        W, H = img.size
        st = a.safe_top if a.safe_top is not None else (212 / 1080 if W >= H else 212 / 1080)
        sb = a.safe_bottom if a.safe_bottom is not None else (852 / 1080 if W >= H else 852 / 1080)
        m = content_metrics(img, st, sb, cfg)
        fw = []
        if m["content_ratio"] < cfg["blank_below"]:
            fw.append({"type": "blank", "type_label": "接近空白",
                       "detail": f"主体区域内容占比 {m['content_ratio']} < {cfg['blank_below']}"})
        elif m["content_ratio"] < cfg["sparse_below"]:
            fw.append({"type": "sparse", "type_label": "内容很少",
                       "detail": f"主体区域内容占比 {m['content_ratio']} < {cfg['sparse_below']}"})
        if boxes_available:
            boxes = json.loads(Path(f["boxes_path"]).read_text(encoding="utf-8"))
            for iss in box_issues(boxes, W, H, st, sb, cfg):
                iss["type_label"] = {"text_overlap": "文字互相重叠", "text_outside_card": "文字超出所属卡片"}[iss["type"]]
                fw.append(iss)
        rec = {"label": f["label"], "line": f.get("line"), "t": f["t"], "text": f.get("text", ""),
               "frame": f["path"], **m, "warnings": fw}
        if fw:
            ap_ = ann_dir / (Path(f["path"]).stem + ".warn.jpg")
            annotate(img, m, fw, f["label"]).save(ap_, quality=88)
            rec["annotated"] = str(ap_)
            flagged_imgs.append((ap_, f"{f['label']} t={f['t']} " + "/".join(sorted({w['type_label'] for w in fw}))))
            for w in fw:
                warnings.append({"label": f["label"], "line": f.get("line"), "t": f["t"], "status": "待复核",
                                 "type": w["type"], "type_label": w["type_label"],
                                 **{k: v for k, v in w.items() if k not in ("type", "type_label")},
                                 "sentence": f.get("text", ""), "annotated": str(ap_)})
        results.append(rec)

    similar_pairs: list[dict] = []
    if not a.no_similar:
        st0 = a.safe_top if a.safe_top is not None else 212 / 1080
        sb0 = a.safe_bottom if a.safe_bottom is not None else 852 / 1080
        try:
            runs, similar_pairs = similar_runs(frames, sentence_spans(tl_for_spans), st0, sb0, cfg)
        except (OSError, ValueError) as e:
            die(f"输入文件缺失或损坏: {e}")
        for run in runs:
            sim_dir = out_dir / "similar"
            sim_dir.mkdir(exist_ok=True)
            sp = sim_dir / ("similar_" + "_".join(f"s{l}" for l in run["lines"]) + ".jpg")
            pair_strip(run, sp)
            w = {"label": "→".join([run["labels"][0], run["labels"][-1]]), "status": "待复核",
                 **run, "annotated": str(sp)}
            warnings.append(w)
            flagged_imgs.append((sp, f"{w['label']} 相邻句画面几乎不变 约{run['span_seconds']}s"))
        if runs and not tl_for_spans:
            notes.append("相邻句相似度：没有时间轴，停留秒数按首句中点到末句中点估算，略短于实际。")

    sheet_path = None
    if flagged_imgs:
        sheet_path = out_dir / "warnings_sheet.jpg"
        sheet(flagged_imgs, sheet_path)

    report = {
        "ok": True,
        "source": source,
        "frames_checked": len(results),
        "thresholds": {k: cfg[k] for k in ("blank_below", "sparse_below", "edge_diff", "bg_window", "text_overlap_ratio",
                                           "outside_card_px", "outside_card_ratio", "container_min_area", "min_alpha",
                                           "similar_width", "similar_grid", "similar_block_diff", "similar_max_blocks")},
        "metric": "content_ratio = 主体区域（标题带下沿到字幕带上沿）中，灰度梯度 > edge_diff 的像素占比（边缘密度）",
        "boxes_available": boxes_available,
        "box_checks": ["text_overlap（文字互相重叠）", "text_outside_card（文字超出所属卡片）"] if boxes_available else [],
        "box_checks_not_done": ["文字压图形：曲线、箭头、人物等图形的包围盒包含大量空白，按包围盒判断容易误报，未做；仍需看图复核"],
        "similar_check": None if a.no_similar else {
            "pairs_compared": len(similar_pairs),
            "rule": "相邻两句中点关键帧的主体区域（标题带与字幕带之间）缩到 similar_width 宽，分成 similar_grid 个格子；"
                    "格子内灰度平均绝对差 > similar_block_diff 算变了；变了的格子 ≤ similar_max_blocks 视为几乎不变。"
                    "章节转场卡和 *_start 帧不参与比较；连续几对几乎不变时合成一段。",
            "pairs": similar_pairs,
        },
        "warning_count": len(warnings),
        "warnings": warnings,
        "warnings_sheet": str(sheet_path) if sheet_path else None,
        "notes": notes + ["所有提示均为「待复核」：刻意留白或设计如此的镜头看图确认后可放行，本检查不会让渲染失败。"],
        "frames": results,
        "elapsed_sec": round(time.time() - t0, 3),
    }
    (out_dir / "shot_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    print(file=sys.stderr)
    sys.exit(0)


if __name__ == "__main__":
    main()
