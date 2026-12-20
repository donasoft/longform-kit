/* LFK core — canvas primitives for vox-halftone editorial style */
(function (g) {
  const LFK = g.LFK = g.LFK || {};
  LFK.PALETTE = LFK.PALETTE || {
    bg: "#FFFDF7", paper: "#E9DBBE", ink: "#131313", accent: "#FFDB26",
    teal: "#8FB4B4", navy: "#183953", plum: "#231425", fg: "#131313",
    title_band: "#FFFDF7", subtitle_band: "#131313", card: "#FFFDF7",
    muted: "#6B7280", highlight: "#FFDB26"
  };
  const cv = document.getElementById("cv");
  const c = cv.getContext("2d");
  LFK.cv = cv; LFK.c = c; g.c = c;
  const TAU = Math.PI * 2, PI = Math.PI, {sin, cos, hypot, min, max, abs, round, floor, ceil, atan2} = Math;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smoothstep = (a, b, t) => { const u = clamp((t - a) / (b - a)); return u * u * (3 - 2 * u); };
  const easeOutCubic = u => 1 - (1 - u) ** 3;
  const easeInOutCubic = u => u < 0.5 ? 4 * u * u * u : 1 - ((-2 * u + 2) ** 3) / 2;
  const backOut = u => { const s = 1.70158; return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2; };
  const fade = (t, a, b, d, e) => smoothstep(a, b, t) * (1 - smoothstep(d, e, t));
  function createRng(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
  function withAlpha(hex, a) {
    const h = String(hex).replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map(x => x + x).join("") : h.slice(0, 6), 16);
    return "rgba(" + (n >> 16) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + a + ")";
  }
  const SANS = '"Noto Sans CJK SC","Noto Sans SC","Helvetica Neue",Arial,sans-serif';
  const SERIF = 'Georgia,"Times New Roman",serif';
  const W = cv.width, H = cv.height;
  const SAFE_TOP = 212, SAFE_BOTTOM = 852;
  function group(fn) { c.save(); fn(); c.restore(); }
  function at(x, y, angle, scale, fn) { group(() => { c.translate(x, y); if (angle) c.rotate(angle); if (scale !== 1) c.scale(scale, scale); fn(); }); }
  function opacity(a, fn) { if (a > 0.001) group(() => { c.globalAlpha *= clamp(a); fn(); }); }
  function gradient(x, y, u, v, ...colors) { const gr = c.createLinearGradient(x, y, u, v); colors.forEach((k, i) => gr.addColorStop(i / (colors.length - 1), k)); return gr; }
  function paint(fill, stroke, w = 1) { if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = w; c.stroke(); } }
  function box(x, y, w, h, r, fill, stroke, lw) {
    c.beginPath();
    if (typeof c.roundRect === "function") c.roundRect(x, y, w, h, r || 0);
    else { c.rect(x, y, w, h); }
    paint(fill, stroke, lw);
  }
  function oval(x, y, rx, ry, fill, stroke, lw) { c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, TAU); paint(fill, stroke, lw); }
  function dot(x, y, r, fill, stroke, lw) { oval(x, y, r, r, fill, stroke, lw); }
  function path(points, fill, stroke, w) {
    c.beginPath(); c.moveTo(points[0], points[1]);
    for (let i = 2; i < points.length; i += 2) c.lineTo(points[i], points[i + 1]);
    if (fill) c.closePath();
    paint(fill, stroke, w);
  }
  const line = (pts, color, w = 2) => path(pts, null, color, w);
  function light(x, y, r, color, strength = 1) {
    const gr = c.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, withAlpha(color, strength));
    gr.addColorStop(1, withAlpha(color, 0));
    c.fillStyle = gr; c.fillRect(x - r, y - r, r * 2, r * 2);
  }
  function shade(blur, y, color, fn) { group(() => { c.shadowBlur = blur; c.shadowColor = color; c.shadowOffsetY = y; fn(); }); }
  function text(str, x, y, size, color, weight = 700, align = "center", stroke = null, sw = 0) {
    c.font = weight + " " + size + "px " + SANS;
    c.textAlign = align; c.textBaseline = "middle";
    if (stroke) { c.lineJoin = "round"; c.strokeStyle = stroke; c.lineWidth = sw; c.strokeText(str, x, y); }
    c.fillStyle = color; c.fillText(str, x, y);
  }
  function textSerif(str, x, y, size, color, weight = 700, align = "center") {
    c.font = (weight >= 700 ? "italic " : "italic ") + weight + " " + size + "px " + SERIF;
    c.textAlign = align; c.textBaseline = "middle";
    c.fillStyle = color; c.fillText(str, x, y);
  }
  function appear(t, t0, d = 0.2) {
    if (t0 <= 0) return { a: 1, s: 1, u: 1 };
    const u = clamp((t - t0) / d);
    return { a: smoothstep(0, 0.55, u), s: 0.86 + 0.14 * backOut(u), u };
  }
  function vignette() {
    const r = hypot(W, H) * 0.55;
    const v = c.createRadialGradient(W / 2, H / 2, r * 0.5, W / 2, H / 2, r);
    v.addColorStop(0, withAlpha("#231425", 0));
    v.addColorStop(1, withAlpha("#231425", 0.18));
    c.fillStyle = v; c.fillRect(0, 0, W, H);
  }
  Object.assign(LFK, {
    TAU, PI, sin, cos, hypot, min, max, abs, round, floor, ceil, atan2,
    clamp, lerp, smoothstep, easeOutCubic, easeInOutCubic, backOut, fade,
    createRng, withAlpha, SANS, SERIF, W, H, SAFE_TOP, SAFE_BOTTOM,
    group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade,
    text, textSerif, appear, vignette
  });
  Object.assign(g, LFK, { LFK });
})(globalThis);
