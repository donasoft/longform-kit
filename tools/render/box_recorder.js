// longform-kit 检查用：记录主画布每次绘制的包围盒（设备坐标）。
// 只在 window.__lfkRecOn(true) 之后记录；不改变任何绘制结果。由 tools/render/cli.py 的
// mode=keyframes + record_boxes，或 tools/qa/shot_check.py 注入。
(() => {
  if (window.__lfkRecorderInstalled) return;
  window.__lfkRecorderInstalled = true;
  const P = CanvasRenderingContext2D.prototype;
  const rec = [];
  let on = false;
  window.__lfkBoxes = rec;
  window.__lfkRecOn = (v) => { on = !!v; if (v) rec.length = 0; };

  const isMain = (ctx) => {
    const cv = ctx && ctx.canvas;
    const main = document.getElementById('cv');
    return !!(cv && main && cv === main);
  };
  const alphaOf = (style) => {
    if (typeof style !== 'string') return 1;
    const m = style.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[,/ ]+/).filter(Boolean); return p.length > 3 ? parseFloat(p[3]) : 1; }
    const h = style.match(/^#([0-9a-f]{4}|[0-9a-f]{8})$/i);
    if (h) { const s = h[1]; return s.length === 4 ? parseInt(s[3] + s[3], 16) / 255 : parseInt(s.slice(6), 16) / 255; }
    return 1;
  };
  const devBox = (ctx, pts) => {
    const m = ctx.getTransform();
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const [x, y] of pts) {
      const dx = m.a * x + m.c * y + m.e, dy = m.b * x + m.d * y + m.f;
      x0 = Math.min(x0, dx); y0 = Math.min(y0, dy); x1 = Math.max(x1, dx); y1 = Math.max(y1, dy);
    }
    const sc = Math.hypot(m.a, m.b);
    return { box: [x0, y0, x1, y1], scale: sc };
  };
  const push = (ctx, kind, b, extra) => {
    if (!on || !isMain(ctx)) return;
    const cb = ctx.__lfkClip;
    if (cb) b = [Math.max(b[0], cb[0]), Math.max(b[1], cb[1]), Math.min(b[2], cb[2]), Math.min(b[3], cb[3])];
    if (!(b[2] > b[0] && b[3] > b[1])) return;
    rec.push(Object.assign({ kind, box: b.map(v => Math.round(v * 10) / 10), alpha: Math.round(ctx.globalAlpha * 1000) / 1000 }, extra || {}));
  };

  const oSave = P.save, oRestore = P.restore;
  P.save = function () { oSave.call(this); (this.__lfkStack = this.__lfkStack || []).push(this.__lfkClip ? this.__lfkClip.slice() : null); };
  P.restore = function () { oRestore.call(this); if (this.__lfkStack && this.__lfkStack.length) this.__lfkClip = this.__lfkStack.pop(); };
  const oReset = P.reset;
  if (oReset) P.reset = function () { this.__lfkClip = null; this.__lfkStack = []; return oReset.call(this); };

  const paths = new WeakMap();
  const getPath = (ctx) => { let p = paths.get(ctx); if (!p) { p = []; paths.set(ctx, p); } return p; };
  const oBegin = P.beginPath;
  P.beginPath = function () { paths.set(this, []); return oBegin.call(this); };
  const add = (ctx, pts) => { const p = getPath(ctx); for (const q of pts) p.push(q); };
  const wrapPts = (name, fn) => { const o = P[name]; if (!o) return; P[name] = function (...a) { fn(this, a); return o.apply(this, a); }; };
  wrapPts('moveTo', (c, a) => add(c, [[a[0], a[1]]]));
  wrapPts('lineTo', (c, a) => add(c, [[a[0], a[1]]]));
  wrapPts('quadraticCurveTo', (c, a) => add(c, [[a[0], a[1]], [a[2], a[3]]]));
  wrapPts('bezierCurveTo', (c, a) => add(c, [[a[0], a[1]], [a[2], a[3]], [a[4], a[5]]]));
  wrapPts('arcTo', (c, a) => add(c, [[a[0], a[1]], [a[2], a[3]]]));
  wrapPts('arc', (c, a) => add(c, [[a[0] - a[2], a[1] - a[2]], [a[0] + a[2], a[1] + a[2]]]));
  wrapPts('ellipse', (c, a) => { const R = Math.max(a[2], a[3]); add(c, [[a[0] - R, a[1] - R], [a[0] + R, a[1] + R]]); });
  wrapPts('rect', (c, a) => add(c, [[a[0], a[1]], [a[0] + a[2], a[1] + a[3]]]));
  wrapPts('roundRect', (c, a) => add(c, [[a[0], a[1]], [a[0] + a[2], a[1] + a[3]]]));

  const oClip = P.clip;
  P.clip = function (...a) {
    const p = getPath(this);
    if (p.length) {
      const b = devBox(this, p).box; const cb = this.__lfkClip;
      this.__lfkClip = cb ? [Math.max(b[0], cb[0]), Math.max(b[1], cb[1]), Math.min(b[2], cb[2]), Math.min(b[3], cb[3])] : b;
    }
    return oClip.apply(this, a);
  };

  const oFill = P.fill, oStroke = P.stroke;
  P.fill = function (...a) {
    const p = getPath(this);
    if (p.length) {
      const al = this.globalAlpha * alphaOf(this.fillStyle);
      if (al > 0.03) push(this, 'fill', devBox(this, p).box, { color: typeof this.fillStyle === 'string' ? this.fillStyle : 'gradient', a2: Math.round(al * 1000) / 1000 });
    }
    return oFill.apply(this, a);
  };
  P.stroke = function (...a) {
    const p = getPath(this);
    if (p.length) {
      const d = devBox(this, p); const lw = (this.lineWidth * d.scale) / 2 + 0.5;
      const al = this.globalAlpha * alphaOf(this.strokeStyle);
      const b = d.box;
      if (al > 0.03) push(this, 'stroke', [b[0] - lw, b[1] - lw, b[2] + lw, b[3] + lw], { color: typeof this.strokeStyle === 'string' ? this.strokeStyle : 'gradient', a2: Math.round(al * 1000) / 1000 });
    }
    return oStroke.apply(this, a);
  };
  const oFR = P.fillRect;
  P.fillRect = function (x, y, w, h) {
    const al = this.globalAlpha * alphaOf(this.fillStyle);
    if (al > 0.03) push(this, 'fillRect', devBox(this, [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]).box, { color: typeof this.fillStyle === 'string' ? this.fillStyle : 'gradient', a2: Math.round(al * 1000) / 1000 });
    return oFR.call(this, x, y, w, h);
  };
  const oSR = P.strokeRect;
  P.strokeRect = function (x, y, w, h) {
    const al = this.globalAlpha * alphaOf(this.strokeStyle);
    if (al > 0.03) push(this, 'stroke', devBox(this, [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]).box, { color: typeof this.strokeStyle === 'string' ? this.strokeStyle : 'gradient', a2: Math.round(al * 1000) / 1000 });
    return oSR.call(this, x, y, w, h);
  };

  const textBox = (ctx, str, x, y) => {
    const m = ctx.measureText(str);
    const size = parseFloat(((ctx.font || '').match(/(\d+(?:\.\d+)?)px/) || [0, 16])[1]);
    let l, r;
    if (isFinite(m.actualBoundingBoxLeft) && isFinite(m.actualBoundingBoxRight)) {
      l = x - m.actualBoundingBoxLeft; r = x + m.actualBoundingBoxRight;
    } else {
      const w = m.width;
      if (ctx.textAlign === 'center') { l = x - w / 2; r = x + w / 2; }
      else if (ctx.textAlign === 'right' || ctx.textAlign === 'end') { l = x - w; r = x; }
      else { l = x; r = x + w; }
    }
    const A = isFinite(m.actualBoundingBoxAscent) ? m.actualBoundingBoxAscent : size * 0.8;
    const D = isFinite(m.actualBoundingBoxDescent) ? m.actualBoundingBoxDescent : size * 0.2;
    const fa = m.fontBoundingBoxAscent || size * 0.88, fd = m.fontBoundingBoxDescent || size * 0.12;
    let base;
    switch (ctx.textBaseline) {
      case 'top': base = y + fa; break;
      case 'hanging': base = y + fa * 0.8; break;
      case 'middle': base = y + (fa - fd) / 2; break;
      case 'bottom': case 'ideographic': base = y - fd; break;
      default: base = y;
    }
    return devBox(ctx, [[l, base - A], [r, base - A], [l, base + D], [r, base + D]]).box;
  };
  const oFT = P.fillText;
  P.fillText = function (str, x, y, maxW) {
    const al = this.globalAlpha * alphaOf(this.fillStyle);
    if (al > 0.03 && String(str).trim()) push(this, 'text', textBox(this, String(str), x, y), { text: String(str), a2: Math.round(al * 1000) / 1000, color: typeof this.fillStyle === 'string' ? this.fillStyle : 'gradient' });
    return oFT.call(this, str, x, y, maxW);
  };
  const oDI = P.drawImage;
  P.drawImage = function (img, ...a) {
    let pts = null;
    if (a.length >= 8) pts = [[a[4], a[5]], [a[4] + a[6], a[5] + a[7]]];
    else if (a.length >= 4) pts = [[a[0], a[1]], [a[0] + a[2], a[1] + a[3]]];
    else if (a.length >= 2) pts = [[a[0], a[1]], [a[0] + (img.width || 0), a[1] + (img.height || 0)]];
    if (pts && this.globalAlpha > 0.03) push(this, 'image', devBox(this, pts).box, { a2: this.globalAlpha });
    return oDI.call(this, img, ...a);
  };
})();
