/* component: cursor-arrow */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
// ---------- 白色光标（沿用模板的箭头造型） ----------
function arrow(x,y,a,s,ghost=false){
  at(x,y,a,s,()=>{
    const shape=[0,0,124,-66,106,-21,174,-21,174,21,106,21,124,66];
    if(ghost){path(shape,'#42D8FF');return}
    shade(17,10,'#080B3266',()=>path(shape,'#101840','#E2F8FF',10));
    path([0,0,124,66,129,73,7,9],'#245FB7','#102251',3);
    path([106,21,174,21,179,28,112,28],'#3987D5','#102251',3);
    path([174,-21,179,-14,179,28,174,21],'#A6EFFF','#102251',3);
    path(shape,gradient(61,-49,74,56,'#FFFFFF','#F6FCFF','#ABDDFF'),'#0C1537',7);
    path([13,0,112,-52,95,-14,166,-14,164,-8,83,2],'#FFFFFF');
    path([15,2,115,56,99,17,170,17,170,10,87,11,98,36],'#5CC3FF');
    line([112,54,98,16,169,16],'#2395EA',2);
  });
}

  LFK.arrow = arrow; g.arrow = arrow;
})(globalThis);
