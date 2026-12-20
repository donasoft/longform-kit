/* LFK core — canvas primitives + palette for desktop-stickman-studio */
(function (g) {
  const LFK = g.LFK = g.LFK || {};
  LFK.PALETTE = LFK.PALETTE || {
    bg: "#191732", accent: "#FF5724", accent2: "#FFBD54", cyan: "#10E6DC", blue: "#346CFA", fg: "#F8F5FF",
    title_band: "#0F0C30", subtitle_band: "#09072B", window_light: "#EBEDFC", window_dark: "#17172E",
    text_dark: "#2B2F55", text_muted: "#8A90B5"
  };
  const cv = document.getElementById("cv");
  const c = cv.getContext("2d");
  LFK.cv = cv; LFK.c = c; g.c = c;
  const TAU = Math.PI * 2, PI = Math.PI, {sin, cos, hypot} = Math;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smoothstep = (a, b, t) => { const u = clamp((t - a) / (b - a)); return u * u * (3 - 2 * u); };
  const easeOutCubic = u => 1 - (1 - u) ** 3;
  const backOut = u => { const s = 1.70158; return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2; };
  const fade = (t, a, b, d, e) => smoothstep(a, b, t) * (1 - smoothstep(d, e, t));
  function createRng(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
  function withAlpha(hex, a) { const n = parseInt(String(hex).slice(1, 7), 16); return "rgba(" + (n >> 16) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + a + ")"; }
  const SANS = '"Noto Sans CJK SC","Noto Sans SC",sans-serif';
  const W = cv.width, H = cv.height;
  const SAFE_TOP = 212, SAFE_BOTTOM = 852;
  function group(fn) { c.save(); fn(); c.restore(); }
  function at(x, y, angle, scale, fn) { group(() => { c.translate(x, y); c.rotate(angle); c.scale(scale, scale); fn(); }); }
  function opacity(a, fn) { if (a > 0) group(() => { c.globalAlpha *= clamp(a); fn(); }); }
  function gradient(x, y, u, v, ...colors) { const gr = c.createLinearGradient(x, y, u, v); colors.forEach((k, i) => gr.addColorStop(i / (colors.length - 1), k)); return gr; }
  function paint(fill, stroke, w = 1) { if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = w; c.stroke(); } }
  function box(x, y, w, h, r, fill, stroke, lw) { c.beginPath(); c.roundRect(x, y, w, h, r); paint(fill, stroke, lw); }
  function oval(x, y, rx, ry, fill, stroke, lw) { c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, TAU); paint(fill, stroke, lw); }
  function dot(x, y, r, fill, stroke, lw) { oval(x, y, r, r, fill, stroke, lw); }
  function path(points, fill, stroke, w) { c.beginPath(); c.moveTo(points[0], points[1]); for (let i = 2; i < points.length; i += 2) c.lineTo(points[i], points[i + 1]); if (fill) c.closePath(); paint(fill, stroke, w); }
  const line = (pts, color, w = 2) => path(pts, null, color, w);
  function light(x, y, r, color, strength = 1) { const gr = c.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, withAlpha(color, strength)); gr.addColorStop(1, withAlpha(color, 0)); c.fillStyle = gr; c.fillRect(x - r, y - r, r * 2, r * 2); }
  function shade(blur, y, color, fn) { group(() => { c.shadowBlur = blur; c.shadowColor = color; c.shadowOffsetY = y; fn(); }); }
  function text(str, x, y, size, color, weight = 700, align = "center", stroke = null, sw = 0) {
    c.font = weight + " " + size + "px " + SANS; c.textAlign = align; c.textBaseline = "middle";
    if (stroke) { c.lineJoin = "round"; c.strokeStyle = stroke; c.lineWidth = sw; c.strokeText(str, x, y); }
    c.fillStyle = color; c.fillText(str, x, y);
  }
  function appear(t, t0, d = 0.2) { if (t0 <= 0) return { a: 1, s: 1, u: 1 }; const u = clamp((t - t0) / d); return { a: smoothstep(0, 0.55, u), s: 0.82 + 0.18 * backOut(u), u }; }
  function shadowFloor(x, y, r = 150) { at(x, y, 0, 1, () => { c.scale(1, 0.1); light(0, 0, r, "#120A2E", 0.55); }); }
  function vignette() {
    const r = hypot(W, H) * 0.52, v = c.createRadialGradient(W / 2, H / 2, r * 0.48, W / 2, H / 2, r);
    v.addColorStop(0, "#0F0C3000"); v.addColorStop(1, "#09072B40"); c.fillStyle = v; c.fillRect(0, 0, W, H);
  }
  Object.assign(LFK, { TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, W, H, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette });
  Object.assign(g, { TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, W, H, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette, LFK });
})(globalThis);
