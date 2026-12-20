#!/usr/bin/env python3
"""对齐检查（边框法）：在每句中点抽帧，用窗口边框定位窗口，再沿扫描线找元件边框，
量「当前已出现的一组元件」外接框到窗口内容区（标题栏以下）四边的边距。
用法：align_check.py <video.mp4> <tag>   输出 <tag>_edges.json 和 <tag>_edges_sheet.png"""
import sys, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
# 用法：align_check.py <video.mp4> <tag> <check.json>
# check.json:
#   windows: {"A": [x, y, w, h], ...}        每个场景窗口外框（设计坐标）
#   samples: [{"label": "s1", "t": 0.974, "window": "A"}, ..., {"label": "tail", ...}]
# 合格参考：|左边距-右边距| 与 |上边距-下边距| 一般不超过约 12 px（阴影、光晕会带来少量偏差）。
if len(sys.argv) < 4:
    raise SystemExit(__doc__)
video, tag, cfg_path = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(cfg_path, encoding='utf-8'))
WIN = {k: dict(x0=v[0], y0=v[1], w=v[2], h=v[3]) for k, v in cfg['windows'].items()}
SAMPLES = cfg['samples']
TITLEBAR_H = cfg.get('titlebar_h', 59)
TOL = cfg.get('tolerance_px', 12)

def runs(idx, gap=3):
    out = []
    for i in idx:
        if out and i - out[-1][1] <= gap: out[-1][1] = i
        else: out.append([i, i])
    return [(a, b) for a, b in out]

def edges_along(im, axis, fixed, a, b, thr):
    res = []
    for i in range(a + 1, b):
        p = im[fixed, i] if axis == 'h' else im[i, fixed]
        q = im[fixed, i - 1] if axis == 'h' else im[i - 1, fixed]
        if np.abs(p - q).sum() > thr: res.append(i)
    return runs(res)

out = []; panels = []
for smp in SAMPLES:
    n, t, sc = smp['label'], smp['t'], smp['window']
    wx, ww = WIN[sc]['x0'], WIN[sc]['w']
    fn = f'{tag}_{n}_{t:.3f}.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', video, '-frames:v', '1', fn], check=True)
    im = np.asarray(Image.open(fn).convert('RGB')).astype(int)
    # 窗口外框：左右边用设计坐标；上下边由 x=wx+8 处的纵向边缘确认
    x0, x1 = wx, wx + ww
    y0, y1 = WIN[sc]['y0'], WIN[sc]['y0'] + WIN[sc]['h']
    cx0, cx1, cy0, cy1 = x0 + 2, x1 - 2, y0 + TITLEBAR_H, y1 - 2
    # 扫描线：横向多条，纵向多条，收集所有边缘段
    hs = []; vs = []
    for y in range(cy0 + 8, cy1 - 6, 6):
        for a, b in edges_along(im, 'h', y, cx0 + 3, cx1 - 3, 22): hs.append((a, b, y))
    for x in range(cx0 + 8, cx1 - 6, 6):
        for a, b in edges_along(im, 'v', x, cy0 + 3, cy1 - 3, 22): vs.append((a, b, x))
    # 元件外接框：横向边缘的最小/最大 x；纵向边缘的最小/最大 y
    xs = [v for a, b, y in hs for v in (a, b)]
    ys = [v for a, b, x in vs for v in (a, b)]
    gx0, gx1, gy0, gy1 = min(xs), max(xs), min(ys), max(ys)
    m = dict(left=int(gx0 - cx0), right=int(cx1 - gx1), top=int(gy0 - cy0), bottom=int(cy1 - gy1))
    r = dict(sentence=n, t=t, scene=sc, content=[cx0, cy0, cx1, cy1], group=[int(gx0), int(gy0), int(gx1), int(gy1)], margin=m,
             dLR=m['left'] - m['right'], dTB=m['top'] - m['bottom'],
             ok=abs(m['left'] - m['right']) <= TOL and abs(m['top'] - m['bottom']) <= TOL)
    out.append(r)
    pic = Image.open(fn).convert('RGB'); d = ImageDraw.Draw(pic)
    d.rectangle([cx0, cy0, cx1, cy1], outline=(0, 190, 0), width=2)
    d.rectangle([gx0, gy0, gx1, gy1], outline=(255, 0, 0), width=3)
    gcx, gcy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
    d.line([gcx - 30, gcy, gcx + 30, gcy], fill=(255, 0, 0), width=3); d.line([gcx, gcy - 30, gcx, gcy + 30], fill=(255, 0, 0), width=3)
    ccx, ccy = (cx0 + cx1) / 2, (cy0 + cy1) / 2
    d.line([ccx - 30, ccy, ccx + 30, ccy], fill=(0, 190, 0), width=3); d.line([ccx, ccy - 30, ccx, ccy + 30], fill=(0, 190, 0), width=3)
    d.rectangle([0, 1010, 900, 1079], fill=(0, 0, 0))
    d.text((12, 1020), f"{n} {sc}  left {m['left']}  right {m['right']}  top {m['top']}  bottom {m['bottom']}   L-R {r['dLR']}  T-B {r['dTB']}", fill=(255, 230, 0))
    pic.save(fn.replace('.png', '_edges.png'))
    panels.append(pic.resize((640, 360)))
    print(f"{'OK ' if r['ok'] else 'NG '}{n!s:>4} {sc} L{m['left']:4d} R{m['right']:4d} T{m['top']:4d} B{m['bottom']:4d}  L-R {r['dLR']:4d}  T-B {r['dTB']:4d}")
cols = 3; rows = (len(panels) + cols - 1) // cols
sheet = Image.new('RGB', (cols * 640, rows * 360), 'white')
for i, p in enumerate(panels): sheet.paste(p, ((i % cols) * 640, (i // cols) * 360))
sheet.save(f'{tag}_edges_sheet.png')
json.dump(out, open(f'{tag}_edges.json', 'w'), ensure_ascii=False, indent=1)
