/* component: stickman */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
// ---------- 火柴人 ----------
function limb(a,b,length,bend){
  const ax=b[0]-a[0], ay=b[1]-a[1], d=hypot(ax,ay)||.001;
  let mx=(a[0]+b[0])/2, my=(a[1]+b[1])/2;
  const bow=Math.sqrt(Math.max(0,length*length-d*d*.25))*bend;
  mx+=-ay/d*bow; my+=ax/d*bow;
  const p=[lerp(a[0],mx,.74),lerp(a[1],my,.74)], q=[lerp(b[0],mx,.74),lerp(b[1],my,.74)];
  c.moveTo(a[0],a[1]);c.lineTo(p[0],p[1]);c.quadraticCurveTo(mx,my,q[0],q[1]);c.lineTo(b[0],b[1]);
}
// pose: x(pelvis), ground, hip height, lean deg, nod deg(relative), 左手腕,右手腕(相对肩), 左脚,右脚(相对x), 手持?
function poseAt(x,g,h,lean,nod,lw,rw,lf,rf){return {x,g,h,lean,nod,lw,rw,lf,rf}}
function mixPose(a,b,u){const o={};for(const k of ['x','g','h','lean','nod'])o[k]=lerp(a[k],b[k],u);for(const k of ['lw','rw','lf','rf'])o[k]=a[k].map((v,i)=>lerp(v,b[k][i],u));return o}
function scarf(t,neck,dir,gust){
  for(const back of [true,false]){
    const top=[],base=[],fold=[];
    const length=(back?90:140)*(1+gust*.25);
    for(let i=0;i<=32;i++){
      const u=i/32,phase=u*8-t*6.2+(back?1.2:0);
      const wave=sin(phase)*12+sin(t*3+u*3)*8;
      const x=neck[0]-dir*u*length;
      const y=neck[1]+u*((back?40:10)-40*gust+wave)-10*sin(PI*u);
      const hh=(back?7:10)*(1-.34*u+.19*sin(phase+.4));
      top.push(x,y-hh);base.unshift(x+u*1.5,y+hh);
      if(i<30)fold.push(x,y+hh*(.45-.37*cos(phase)));
    }
    const end=top.length-2;
    const tint=gradient(neck[0]-dir*length,0,neck[0],0,'#0399BA','#12EAD8','#01B9C1','#04657E');
    path([...top,top[end]+7,(top[end+1]+base[1])/2,...base],back?'#007787':tint,'#083D60',1.4);
    if(!back){line(fold,'#0089978A',1.6);line(top,'#91FFF0',2)}
  }
}
function drawStick(t,p,dir,opt={}){
  const s=opt.scale||1;
  at(p.x,p.g,0,s,()=>{
    const x=0, y=-p.h, a=p.lean*PI/180*dir;
    const neck=[x+90*sin(a),y-90*cos(a)];
    const n=a+p.nod*PI/180*dir;
    const head=[neck[0]+46*sin(n),neck[1]-46*cos(n)];
    const orange=gradient(0,head[1]-42,0,0,'#FF9118','#FF5A08','#FF4803','#FF6B0B');
    const edge=gradient(head[0]-64,head[1],head[0]+65,head[1]+30,'#FFEE95','#FFF1C9','#FFD886');
    const ink=(w,far)=>{paint(null,'#972B1C',w+2.6);paint(null,edge,w+1.6);paint(null,far?'#E64009':orange,w-.6)};
    light(neck[0],neck[1],142,'#FF8327',.15);
    scarf(t,neck,dir,opt.gust||0);
    const sh=neck;
    const L=[sh[0]+dir*p.lw[0],sh[1]+p.lw[1]], R=[sh[0]+dir*p.rw[0],sh[1]+p.rw[1]];
    const hip=[x,y];
    c.lineCap='round';
    c.beginPath();limb(sh,L,61,1*dir);ink(16,true);
    c.beginPath();limb(hip,[dir*p.lf[0],-8+p.lf[1]],71,-1*dir);ink(16,true);
    c.beginPath();limb(hip,[dir*p.rf[0],-8+p.rf[1]],71,-1*dir);ink(17);
    c.beginPath();limb(sh,R,61,1*dir);ink(17);
    c.beginPath();c.moveTo(x,y);c.quadraticCurveTo(49*sin(a)-6*dir,y-46*cos(a),neck[0],neck[1]);ink(19);
    dot(x,y,9.5,orange);
    const ball=c.createRadialGradient(head[0]-19*dir,head[1]-25,0,head[0]-9*dir,head[1]-9,54);
    ['#FF921A','#FF7305','#FF5900','#F43D04','#BD3013'].forEach((k,i)=>ball.addColorStop(i/4,k));
    dot(head[0],head[1],40,ball,edge,3.4);
    c.beginPath();c.arc(head[0],head[1],39,PI*1.08,PI*1.78);paint(null,'#FFBE36',2);
    at(neck[0],neck[1]+1,a*.7,1,()=>{c.scale(dir,1);
      box(-18,-6,35,13,6,gradient(0,-6,0,7,'#1AF3DA','#00BDBA','#00708D'),'#075471',1.6);
      line([-14,-4,12,-3],'#82FFF1',1.8);dot(-16,0,7,'#0ADAC8','#05667D',1.7);
    });
    if(opt.notice>0)opacity(opt.notice,()=>at(head[0],head[1],-.34*dir,1,()=>{c.scale(dir,1);
      for(const an of [-.44,0,.44])at(0,0,an,1,()=>path([-3,-60,-6,-85,5,-85,3,-60],'#FFBD2C','#7D341C',2));
    }));
    if(opt.pencil){
      // 右手握着的铅笔
      const tip=opt.pencilTip;
      const ang=Math.atan2(tip[1]-R[1],tip[0]-R[0]);
      group(()=>{c.translate(p.x+(R[0])*s,p.g+R[1]*s);c.rotate(ang);c.scale(s,s);
        box(-26,-7,70,14,3,'#FFC94A','#8A4B12',2);path([44,-7,62,0,44,7],'#F3D7A8','#8A4B12',2);path([56,-2.5,62,0,56,2.5],'#3A2A2A');
        box(-34,-7,9,14,2,'#F28CA6','#8A4B12',2);box(-26,-7,6,14,0,'#C9CEDD','#8A4B12',1.5);
      });
    }
    return head;
  });
}

  LFK.limb = limb; g.limb = limb;
  LFK.poseAt = poseAt; g.poseAt = poseAt;
  LFK.mixPose = mixPose; g.mixPose = mixPose;
  LFK.scarf = scarf; g.scarf = scarf;
  LFK.drawStick = drawStick; g.drawStick = drawStick;
})(globalThis);
