/* component: source-card */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
// ================= 分镜组 2：句 4–5 公开帖子 / 核对过出处的资料 =================
// 图标、文字、徽章都按卡片高度自适应，并在卡片内垂直居中，不超出卡片边框。
function sourceCard(cx,cy,w,h,p,kind,title,sub,col,ck){
  opacity(p.a,()=>at(cx,cy+(1-p.u)*30,0,p.s,()=>{
    shade(24,12,'#00000077',()=>box(-w/2,-h/2,w,h,26,gradient(0,-h/2,0,h/2,'#2C2A54','#1D1C3A'),col,3));
    // 图标区：边长不超过卡片高度减去上下内边距（原设计 h=160 时为 124），垂直居中
    const pad=Math.max(10,h*0.11);
    const side=Math.min(124,h-2*pad,w*0.3), k=side/124;
    const ix=-w/2+48+(124-side)/2+side/2, iy=0;
    box(ix-side/2,iy-side/2,side,side,24*k,withAlpha(col,.16),col,2.5);
    at(ix,iy,0,k,()=>{
      if(kind==='post'){
        // 帖子：带头像的短文卡片
        box(-44,-40,88,80,8,'#F8F5FF');
        dot(-28,-22,9,col);
        line([-14,-26,32,-26],'#8A90B5',4);line([-14,-16,20,-16],'#B8BDD6',3);
        line([-34,2,34,2],'#525C7A',4);line([-34,14,26,14],'#525C7A',4);line([-34,26,8,26],'#525C7A',4);
      }else{
        LFK.icon('folder',0,0,70,col);
        // 放大镜
        dot(30,30,17,null,'#FFFFFF',5);line([42,42,56,56],'#FFFFFF',6);
      }
    });
    // 文字：标题、副标题作为一组与图标垂直居中；卡片变矮时随之缩小
    const tx=ix+side/2+28;
    const titleSize=Math.min(52,h*0.325), subSize=Math.min(30,h*0.19);
    text(title,tx,-31*titleSize/52,titleSize,'#FFFFFF',800,'left');
    text(sub,tx,31*titleSize/52,subSize,'#AEB6E6',500,'left');
    // 徽章与副标题同一行：标题较长时不会压到徽章，同时完整留在卡片内
    const br=Math.min(32,h*0.2);
    LFK.checkBadge(w/2-30-br,31*titleSize/52,br,ck);
  }));
}

  LFK.sourceCard = sourceCard; g.sourceCard = sourceCard;
})(globalThis);
