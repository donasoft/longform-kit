/* component: window-shell */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
// ---------- 窗口外壳 ----------
function shell(w,h,dark){
  const edge=dark?'#615980':'#DDE2FC';
  shade(38,21,'#09041FA8',()=>box(0,0,w,h,19,dark?'#17172E':'#EBEDFC'));
  box(0,0,w,h,19,gradient(0,0,0,65,...(dark?['#393650','#272440']:['#FFFFFF','#DEE3F6'])),edge,2);
  box(2,2,w-4,h-4,17,null,'#FFFFFF38',1.5);
  line([1,58,w-1,58],dark?'#100E21':'#B8BDD6',2);
  ['#FF655B','#FFBF41','#32CD82'].forEach((col,i)=>dot(30+i*26,29,8.3,col,'#0002',1.5));
  for(let i=0;i<3;i++)dot(w-54+11*i,29,2.6,dark?'#C3C4E7':'#525C7A');
}

// 窗口：始终完全可见（不做开场淡入）
function windowAt(x,y,w,h,dark,title,iconName,iconColor,draw,k=null){
  const kk=k||{a:1,s:1,dy:0};
  opacity(kk.a,()=>at(x+w/2,y+h/2+kk.dy,0,kk.s,()=>at(-w/2,-h/2,0,1,()=>{
    shell(w,h,dark);
    if(iconName) LFK.icon(iconName,150*(w/820),29,26,iconColor);
    text(title,w/2+12,30,25,dark?'#EBEBFF':'#44496B',700);
    box(1,59,w-2,h-60,0,dark?gradient(0,59,0,h,'#100F26','#171938','#090F25'):gradient(0,59,0,h,'#EEF2FD','#FFFFFF','#F1F3FF'));
    if(draw) draw();
  })));
}

  LFK.shell = shell; g.shell = shell;
  LFK.windowAt = windowAt; g.windowAt = windowAt;
})(globalThis);
