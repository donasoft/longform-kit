/* component: potato-avatar */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
function potatoAvatar(ax,ay,sc=1){
  at(ax,ay,0,sc,()=>{
    shade(20,10,'#1B1A4A33',()=>oval(0,0,112,92,gradient(-100,-90,100,90,'#E8B77A','#B97A3E','#8C5426'),'#6E3F1B',4));
    for(const [dx,dy,r] of [[-50,-20,7],[30,-40,6],[60,25,8],[-20,40,6],[10,-5,5],[-70,30,5]]) dot(dx,dy,r,'#8C542666');
    dot(-34,-6,9,'#3A2214'); dot(34,-6,9,'#3A2214');
    c.beginPath();c.arc(0,14,26,.2*PI,.8*PI);paint(null,'#3A2214',5);
  });
}

  LFK.potatoAvatar = potatoAvatar; g.potatoAvatar = potatoAvatar;
})(globalThis);
