/* component: check-badge */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
function checkBadge(x,y,r,u){
  if(u<=0)return; const s=.4+.6*backOut(u);
  at(x,y,0,s,()=>{shade(10,4,'#0005',()=>dot(0,0,r,'#2ECC71','#FFFFFF',3));
    const k=r/26; line([-12*k,0,-3*k,10*k,14*k,-10*k],'#FFFFFF',5*k)});
}

  LFK.checkBadge = checkBadge; g.checkBadge = checkBadge;
})(globalThis);
