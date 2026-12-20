/* component: sticky-note */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;

function stickyNote(cx, cy, opts) {
  opts = opts || {};
  const rot = opts.rotate != null ? opts.rotate : -0.012;
  const w = opts.w || 1040, h = opts.h || 400;
  const heading = opts.heading || "原文提醒";
  const lines = opts.lines || [];
  at(cx, cy, rot, opts.scale || 1, () => {
    shade(26, 12, "#1B1A4A33", () => box(-w/2, -h/2, w, h, 18, gradient(0, -h/2, 0, h/2, "#FFF6D6", "#FFE9A8"), "#E2C57A", 2));
    box(-70, -h/2 - 22, 140, 44, 6, "#FF9A6BAA");
    text(heading, 0, -h/2 + 60, 44, "#8A5A1C", 700);
    line([-w/2 + 90, -h/2 + 100, w/2 - 90, -h/2 + 100], "#E2C57A", 2);
    let y = -20;
    for (const ln of lines) {
      const size = ln.size || 48, weight = ln.weight || 700, col = ln.color || "#2B2F55";
      text(ln.text, 0, y, size, col, weight);
      if (ln.underline) {
        const ul = ln.underline;
        c.font = weight + " " + size + "px " + SANS;
        const fw = c.measureText(ln.text).width;
        box(-fw / 2, y + size * 0.55, fw * ul, Math.max(8, size * 0.12), 6, "#FF8A3D");
      }
      y += (ln.gap != null ? ln.gap : size + 24);
    }
  });
}

  LFK.stickyNote = stickyNote; g.stickyNote = stickyNote;
})(globalThis);
