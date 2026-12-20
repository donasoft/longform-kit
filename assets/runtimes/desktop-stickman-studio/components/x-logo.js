/* component: x-logo */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
function xLogo(x,y,sz,col){
  at(x,y,0,sz/32,()=>{c.lineCap='round';line([-13,-14,13,14],col,5.2);line([13,-14,-13,14],col,5.2)});
}

  LFK.xLogo = xLogo; g.xLogo = xLogo;
})(globalThis);
