(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const P = LFK.PALETTE;
  const {
    W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut,
    withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient,
    box, oval, dot, path, line, shade, text, textSerif, appear
  } = LFK;

  function rr(x, y, w, h, r, fill, stroke, lw) { box(x, y, w, h, r, fill, stroke, lw); }

  function card(cx, cy, w, h, opts = {}) {
    const r = opts.r ?? 18;
    shade(opts.shadowBlur ?? 18, opts.shadowY ?? 8, withAlpha(P.ink || "#131313", 0.18), () => {
      rr(cx - w / 2, cy - h / 2, w, h, r, opts.fill || P.card || "#FFFDF7", opts.stroke || withAlpha(P.ink || "#131313", 0.12), opts.lw || 2);
    });
    if (opts.border) rr(cx - w / 2, cy - h / 2, w, h, r, null, opts.border, opts.borderW || 3);
  }

  function pill(cx, cy, label, opts = {}) {
    c.font = "800 " + (opts.size || 28) + "px " + SANS;
    const tw = c.measureText(label).width;
    const pad = opts.pad ?? 22;
    const h = opts.h || ((opts.size || 28) + 22);
    const w = tw + pad * 2;
    rr(cx - w / 2, cy - h / 2, w, h, h / 2, opts.fill || (P.accent || "#FFDB26"), opts.stroke || null, opts.lw || 0);
    text(label, cx, cy + 1, opts.size || 28, opts.fg || (P.ink || "#131313"), 800);
    return { w, h };
  }

  function chip(cx, cy, label, opts = {}) {
    c.font = "700 " + (opts.size || 26) + "px " + SANS;
    const tw = c.measureText(label).width;
    const pad = opts.pad ?? 18;
    const h = opts.h || ((opts.size || 26) + 18);
    const w = tw + pad * 2;
    rr(cx - w / 2, cy - h / 2, w, h, 8, opts.fill || (P.ink || "#131313"), null, 0);
    text(label, cx, cy + 1, opts.size || 26, opts.fg || "#FFFDF7", 700);
    return { w, h };
  }

  function highlighter(x, y, w, h, a = 1) {
    opacity(a, () => {
      rr(x, y, w, h, 4, withAlpha(P.accent || "#FFDB26", 0.85));
    });
  }

  function markerLine(x1, y1, x2, y2, u = 1, w = 14) {
    if (u <= 0) return;
    const ex = lerp(x1, x2, clamp(u));
    const ey = lerp(y1, y2, clamp(u));
    c.lineCap = "round";
    line([x1, y1, ex, ey], withAlpha(P.accent || "#FFDB26", 0.9), w);
  }

  function callout(cx, cy, label, opts = {}) {
    c.font = "800 " + (opts.size || 32) + "px " + SANS;
    const tw = c.measureText(label).width;
    const padX = 22, padY = 16;
    const w = tw + padX * 2, h = (opts.size || 32) + padY * 2;
    shade(10, 4, withAlpha(P.ink || "#131313", 0.2), () => {
      rr(cx - w / 2, cy - h / 2, w, h, 10, opts.fill || (P.ink || "#131313"));
    });
    text(label, cx, cy + 1, opts.size || 32, opts.fg || "#FFFDF7", 800);
  }

  function arrow(x1, y1, x2, y2, col, w = 5, u = 1) {
    if (u <= 0) return;
    const ex = lerp(x1, x2, u), ey = lerp(y1, y2, u);
    c.lineCap = "round";
    line([x1, y1, ex, ey], col, w);
    if (u > 0.92) {
      const a = Math.atan2(y2 - y1, x2 - x1);
      at(x2, y2, a, 1, () => path([0, 0, -18, -10, -18, 10], col));
    }
  }

  function bigNumber(cx, cy, num, label, opts = {}) {
    text(num, cx, cy - (opts.label ? 18 : 0), opts.size || 92, opts.color || (P.ink || "#131313"), 900);
    if (label) text(label, cx, cy + 48, opts.labelSize || 28, opts.labelColor || (P.muted || "#6B7280"), 600);
  }

  function sectionLabel(x, y, label) {
    pill(x, y, label, { size: 22, h: 40, fill: P.accent || "#FFDB26", fg: P.ink || "#131313" });
    text("心理学原理", x + 120, y, 20, P.muted || "#6B7280", 600, "left");
  }

  LFK.rr = rr; g.rr = rr;
  LFK.card = card; g.card = card;
  LFK.pill = pill; g.pill = pill;
  LFK.chip = chip; g.chip = chip;
  LFK.highlighter = highlighter; g.highlighter = highlighter;
  LFK.markerLine = markerLine; g.markerLine = markerLine;
  LFK.callout = callout; g.callout = callout;
  LFK.arrow = arrow; g.arrow = arrow;
  LFK.bigNumber = bigNumber; g.bigNumber = bigNumber;
  LFK.sectionLabel = sectionLabel; g.sectionLabel = sectionLabel;

  function paperCard(cx, cy, w, h, opts = {}) {
    card(cx, cy, w, h, { r: opts.r ?? 14, fill: opts.fill || "#FFFDF7", stroke: withAlpha(P.ink || "#131313", 0.16), lw: 2.5, border: opts.border, borderW: opts.borderW });
    const x0 = cx - w / 2, y0 = cy - h / 2;
    rr(x0 + 18, y0 - 8, 70, 22, 3, withAlpha(P.accent || "#FFDB26", 0.85));
    rr(x0 + w - 88, y0 + h - 14, 70, 22, 3, withAlpha(P.teal || "#8FB4B4", 0.7));
    rr(x0 + 24, y0 + 24, w - 48, 3, 1, withAlpha(P.ink || "#131313", 0.06));
  }

  function drawCurve(pts, col, w = 4, fill = null, u = 1) {
    if (pts.length < 4 || u <= 0) return;
    const n = Math.max(2, Math.floor((pts.length / 2) * clamp(u)));
    c.beginPath();
    c.moveTo(pts[0], pts[1]);
    for (let i = 1; i < n; i++) c.lineTo(pts[i * 2], pts[i * 2 + 1]);
    if (fill) {
      const lastX = pts[(n - 1) * 2], lastY = pts[(n - 1) * 2 + 1];
      c.lineTo(lastX, fill); c.lineTo(pts[0], fill); c.closePath();
      c.fillStyle = fill; c.fill();
      c.beginPath(); c.moveTo(pts[0], pts[1]);
      for (let i = 1; i < n; i++) c.lineTo(pts[i * 2], pts[i * 2 + 1]);
    }
    c.strokeStyle = col; c.lineWidth = w; c.lineJoin = "round"; c.lineCap = "round"; c.stroke();
  }

  function stepRail(cx, cy, steps, active, u = 1) {
    // horizontal 5-step rail
    const n = steps.length;
    const gap = 210;
    const x0 = cx - ((n - 1) * gap) / 2;
    for (let i = 0; i < n; i++) {
      const x = x0 + i * gap;
      const on = i <= active;
      const a = appear(1, 0, 0.01); // dummy
      const show = clamp(u * n - i);
      if (show <= 0) continue;
      opacity(smoothstep(0, 1, show), () => {
        if (i > 0) {
          const prev = x0 + (i - 1) * gap;
          line([prev + 48, cy, x - 48, cy], withAlpha(P.ink || "#131313", on ? 0.55 : 0.2), 4);
        }
        oval(x, cy, 28, 28, on ? (P.accent || "#FFDB26") : "#FFFDF7", P.ink || "#131313", 4);
        text(String(i + 1), x, cy + 1, 28, P.ink || "#131313", 900);
        text(steps[i], x, cy + 58, 28, on ? (P.ink || "#131313") : withAlpha(P.ink || "#131313", 0.45), 700);
      });
    }
  }

  LFK.paperCard = paperCard; g.paperCard = paperCard;
  LFK.drawCurve = drawCurve; g.drawCurve = drawCurve;
  LFK.stepRail = stepRail; g.stepRail = stepRail;

})(globalThis);
