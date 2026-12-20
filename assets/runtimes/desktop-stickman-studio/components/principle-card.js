/* component: principle-card */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;

function principleCard(x, y, w, h, opts) {
  opts = opts || {};
  const col = opts.color || "#4C86FF";
  const act = opts.active != null ? opts.active : 1;
  const title = opts.title || "";
  const n = opts.n || "";
  at(x + w / 2, y + h / 2, 0, 1 + 0.025 * act, () => {
    c.translate(0, -12 * act);
    shade(act > 0 ? 34 : 14, 10, act > 0 ? withAlpha(col, 0.7) : "#1B1A4A2A", () =>
      box(-w / 2, -h / 2, w, h, 26, gradient(0, -h / 2, 0, h / 2, "#FFFFFF", "#F1F3FF"), act > 0 ? col : "#D3DAF1", act > 0 ? 5 : 2)
    );
    group(() => { c.beginPath(); c.roundRect(-w / 2, -h / 2, w, 14, [26, 26, 0, 0]); c.fillStyle = act > 0 ? col : "#C9D0EC"; c.fill(); });
    if (n) text(n, -w / 2 + 36, -h / 2 + 48, 36, act > 0 ? col : "#B8BDD6", 800, "left");
    if (opts.icon) LFK.icon(opts.icon, w / 2 - 40, -h / 2 + 48, 36, act > 0 ? col : "#B8BDD6");
    text(title, 0, 20, 36, act > 0 ? "#2B2F55" : "#8A90B5", 800);
    if (opts.body) opts.body(act, col, w, h);
  });
}

  LFK.principleCard = principleCard; g.principleCard = principleCard;
})(globalThis);
