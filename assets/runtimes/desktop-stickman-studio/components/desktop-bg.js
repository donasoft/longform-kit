/* component: desktop-bg */
(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const { W, H, TAU, PI, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut, fade, createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity, gradient, paint, box, oval, dot, path, line, light, shade, text, appear, shadowFloor, vignette } = LFK;
// ---------- 图标 ----------
function icon(name,x,y,sz,col,fill){
  at(x,y,0,sz/32,()=>{
    c.lineCap='round';c.lineJoin='round';
    switch(name){
      case 'pointer': path([-10,-14,-9,9,-3,4,3,15,9,12,3,1,12,0],col);break;
      case 'pen': path([-12,12,-7,-5,5,-10,11,-4,6,8],fill,col,2.6);line([-12,12,-1,1],col,2.4);dot(-1,1,3,col);line([6,-14,15,-5],col,4);break;
      case 'folder': path([-14,-9,-4,-9,-1,-5,14,-5,14,10,-14,10],fill||null,col,2.6);break;
      case 'code': line([-5,-10,-13,0,-5,10],col,3);line([5,-10,13,0,5,10],col,3);line([2,-12,-2,12],col,3);break;
      case 'layers': path([0,-13,14,-6,0,1,-14,-6],null,col,2.6);line([-14,1,0,8,14,1],col,2.6);line([-14,7,0,14,14,7],col,2.6);break;
      case 'bolt': path([2,-15,-10,2,-1,2,-3,15,10,-3,1,-3],col);break;
      case 'ring': dot(0,0,11,null,col,3);break;
      case 'photo': box(-13,-11,26,22,3,null,col,2.6);dot(-5,-4,3,col);path([-11,8,-3,-1,3,5,7,1,12,8],col);break;
      case 'music': dot(-6,9,4.5,col);dot(8,6,4.5,col);line([-2,9,-2,-10,12,-13,12,6],col,2.6);break;
      case 'trash': box(-9,-8,18,21,2,null,col,2.6);line([-12,-9,12,-9],col,2.6);line([-4,-12,4,-12],col,2.6);break;
      case 'send': path([-13,-11,14,0,-13,11,-8,0],col);break;
      case 'spark': path([0,-15,4,-4,15,0,4,4,0,15,-4,4,-15,0,-4,-4],col);break;
    }
  });
}

// ---------- 黄昏壁纸（沿用模板画法） ----------
function wallpaper(w,h){
  const cv=document.createElement('canvas');cv.width=w;cv.height=h;
  const g=cv.getContext('2d'), rng=createRng(126), horizon=.63*h, sun=.345*w;
  const poly=(pts,color)=>{g.beginPath();for(const [x,y] of pts)g.lineTo(x,y);g.closePath();g.fillStyle=color;g.fill()};
  const band=(y0,y1,stops)=>{const a=g.createLinearGradient(0,y0,0,y1);stops.forEach(([u,color])=>a.addColorStop(u,color));g.fillStyle=a;g.fillRect(0,y0,w,y1-y0)};
  band(0,horizon,[[0,'#171641'],[.31,'#593E90'],[.57,'#D36495'],[.76,'#FF9669'],[1,'#FFE49A']]);
  const halo=g.createRadialGradient(sun,h*.475,0,sun,h*.475,h*.44);
  halo.addColorStop(0,'#FFFEC3');halo.addColorStop(.25,'#FF923A89');halo.addColorStop(1,'#FF526500');
  g.fillStyle=halo;g.fillRect(0,0,w,horizon);
  for(let i=0;i<155;i++){const x=rng()*w,y=rng()*.34*h,r=rng()*1.75;g.fillStyle='rgba(255,244,224,'+rng()*.86+')';g.fillRect(x-r,y-r,2*r,2*r);if(i%14===0){g.fillRect(x-.6,y-5,1.2,10);g.fillRect(x-4,y-.6,8,1.2)}}
  g.fillStyle='#FFFAC8';g.beginPath();g.arc(sun,h*.47,Math.min(w,h)*.092,0,TAU);g.fill();
  for(let i=0;i<44;i++){const x=rng()*w,y=(.19+rng()*.35)*h,d=(.03+rng()**3*.25)*w;poly([[x-d,y],[x-d*.16,y-d*.035],[x+d*.15,y-d*.03],[x+d,y],[x+d*.4,y+2]],i%4?'#FFC18B44':'#FFE9AB99')}
  for(let k=0;k<3;k++){
    const pts=[];
    for(let i=0;i<=72;i++){const x=i*w/72;const y=h*(.474+k*.062+.048*sin(9*i/72+2*k-1.42)+.025*sin(i*.37+k)+rng()*.033);pts.push([x,y])}
    poly([...pts,[w,horizon],[0,horizon]],['#AA527C','#6B437D','#3D3268'][k]);
    for(let i=1;i<72;i++){const [x,y]=pts[i],[a,b]=pts[i-1];if((b-y)*(x-sun)>0)poly([[a,b],[x,y],[(a+x)/2+(sun-x)*.09,y+.065*h]],['#F788835E','#CB65974F','#84559966'][k])}
  }
  band(horizon,h,[[0,'#F49288'],[.24,'#83497D'],[.67,'#343067'],[1,'#0C1334']]);
  for(let i=0;i<500;i++){const z=rng(),x=sun+(rng()-.5)*w*(.17+z*.82),y=horizon+z*h*.37;g.fillStyle=Math.abs(x-sun)<w*(.032+z*.085)?'#FFCF78A6':'#FFCFA324';g.fillRect(x,y,(.004+rng()*.075)*w,1+rng()*3)}
  for(const side of [-1,1]){
    const col=side>0?'#181837':'#272048';
    for(let i=0;i<w;i+=4){
      const x=side<0?i:w-i,a=i/w;const y=h*(.568+a*(side<0?1.15:.58)+.026*sin(a*23+side));
      if(y>=h)continue;g.fillStyle=col;g.fillRect(x,y,5,h-y);
      const r=(rng()**3*.096+.015)*h;
      for(let j=0;j<=3;j++){const d=r*(.06+j*.036),bottom=y-r*(.56-.19*j);poly([[x-d,bottom],[x,bottom-r*.48],[x+d,bottom]],col)}
    }
  }
  return cv;
}

const wall=wallpaper(Math.ceil(W*1.08),Math.ceil(H*1.08));
function desktop(t){
  c.drawImage(wall,(W-wall.width)*(.5+.06*sin(t*.25)),(H-wall.height)*(.5+.05*cos(t*.2)));
  for(let i=0;i<38;i++){const x=W*((i*.618+t*.009)%1),y=H*((i*.29+1-t*.016)%1);dot(x,y,1.2+i%3,withAlpha('#FFD7AA',.14+.2*sin(i+t*1.6)**2))}
}

// ================= 标题与字幕 =================
function bands(){
  let g=c.createLinearGradient(0,0,0,SAFE_TOP+10);
  g.addColorStop(0,'rgba(12,10,38,.66)');g.addColorStop(.75,'rgba(16,12,46,.46)');g.addColorStop(1,'rgba(16,12,46,0)');
  c.fillStyle=g;c.fillRect(0,0,W,SAFE_TOP+10);
  g=c.createLinearGradient(0,SAFE_BOTTOM-16,0,H);
  g.addColorStop(0,'rgba(8,8,30,0)');g.addColorStop(.2,'rgba(8,8,30,.74)');g.addColorStop(1,'rgba(6,6,24,.92)');
  c.fillStyle=g;c.fillRect(0,SAFE_BOTTOM-16,W,H-SAFE_BOTTOM+16);
}

function dock(t){
  const a=smoothstep(.3,.9,t);
  opacity(a,()=>at(W/2,840,0,.62,()=>{
    box(-240,-39,480,78,24,'#17152EC9','#FFFFFF68',1.8);
    ['folder','photo','pen','code','music','layers','trash'].forEach((n,i)=>{
      const x=(i-3)*66,color=['#389EFA','#29BA9E','#FF6842','#675AF4','#F3436E','#3794EB','#A9ADC9'][i];
      box(x-25,-26,50,50,13,gradient(x,-25,x,22,'#FFFFFF',color,color),'#FFFFFF85',1.2);
      icon(n,x,0,32,'#FFFFFF');
      if(i===2||i===3)dot(x,31,2.8,'#FFFFFF');
    });
  }));
}

// Horizontal safe margin ~140px; max TWO subtitle lines; never break mid-word for English.
const SUB_SAFE_X = 140;
const SUB_MAX_W = () => W - SUB_SAFE_X * 2;

function measureSub(txt, size) {
  c.font = "700 " + size + "px " + SANS;
  return c.measureText(txt).width;
}

function avoidMidWord(txt, cut) {
  let c0 = cut;
  while (c0 > 4 && /[A-Za-z0-9]/.test(txt[c0 - 1]) && /[A-Za-z0-9]/.test(txt[c0])) c0--;
  return c0 > 4 ? c0 : cut;
}

function splitAtPref(txt, maxW, size) {
  if (measureSub(txt, size) <= maxW) return [txt];
  const prefs = ["，", "、", "；", "：", "。", " ", "—", "-", "·"];
  let best = -1;
  for (let i = 0; i < txt.length; i++) {
    if (prefs.includes(txt[i])) {
      const left = txt.slice(0, i + 1);
      if (measureSub(left, size) <= maxW) best = i;
    }
  }
  if (best >= 4) return [txt.slice(0, best + 1), txt.slice(best + 1)];
  let lo = 1, hi = txt.length - 1, cut = Math.floor(txt.length / 2);
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (measureSub(txt.slice(0, mid), size) <= maxW) { cut = mid; lo = mid + 1; }
    else hi = mid - 1;
  }
  cut = avoidMidWord(txt, cut);
  return [txt.slice(0, cut), txt.slice(cut)];
}

function wrapSubMeasuredRaw(txt) {
  const prefsHas = (ch) => ["，", "、", "；", "：", "。", " ", "—", "-", "·"].includes(ch);
  const maxW = SUB_MAX_W();
  if (measureSub(txt, 78) <= maxW) return { parts: [txt], size: 78 };
  for (const size of [72, 68, 64, 60]) {
    const [a, rest] = splitAtPref(txt, maxW, size);
    if (!rest) {
      if (measureSub(a, size) <= maxW) return { parts: [a], size };
      continue;
    }
    if (measureSub(rest, size) <= maxW && measureSub(a, size) <= maxW) {
      return { parts: [a.replace(/\s+$/, ""), rest.replace(/^\s+/, "")], size };
    }
    let lo = 4, hi = txt.length - 4, ok = -1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      let m = mid;
      for (let d = 0; d < 16; d++) {
        if (mid - d >= 4 && prefsHas(txt[mid - d])) { m = mid - d + 1; break; }
        if (mid + d < txt.length - 4 && prefsHas(txt[mid + d])) { m = mid + d + 1; break; }
      }
      m = avoidMidWord(txt, m);
      const L = txt.slice(0, m).replace(/\s+$/, "");
      const R = txt.slice(m).replace(/^\s+/, "");
      if (!L || !R) { hi = mid - 1; continue; }
      const lOk = measureSub(L, size) <= maxW;
      const rOk = measureSub(R, size) <= maxW;
      if (lOk && rOk) { ok = m; lo = mid + 1; }
      else if (!lOk) hi = mid - 1;
      else lo = mid + 1;
    }
    if (ok > 0) {
      return {
        parts: [txt.slice(0, ok).replace(/\s+$/, ""), txt.slice(ok).replace(/^\s+/, "")],
        size,
      };
    }
  }
  const size = 56;
  const mid = avoidMidWord(txt, Math.floor(txt.length / 2));
  return {
    parts: [txt.slice(0, mid).replace(/\s+$/, ""), txt.slice(mid).replace(/^\s+/, "")],
    size,
  };
}

function wrapSubMeasured(txt) {
  return wrapSubMeasuredRaw(String(txt || ""));
}

function fitTitleSize(titleText, maxSize, minSize, maxW) {
  for (let size = maxSize; size >= minSize; size -= 2) {
    if (measureSub(titleText, size) <= maxW) return size;
  }
  return minSize;
}

function titles(t, titleText) {
  if (!titleText) return;
  const maxW = W - 160;
  const size = fitTitleSize(String(titleText), 64, 40, maxW);
  text(titleText, W / 2, 104, size, "#FFFFFF", 700, "center", "rgba(20,14,40,.85)", 8);
}
function subtitles(t, subs) {
  for (let i = 0; i < subs.length; i++) {
    const [a, b, txt] = subs[i];
    if (t >= a && (t < b || (i === subs.length - 1 && t >= b))) {
      const { parts, size } = wrapSubMeasured(String(txt || ""));
      if (parts.length === 1) {
        text(parts[0], W / 2, 968, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.75)", 9);
      } else {
        text(parts[0], W / 2, 922, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.75)", 9);
        text(parts[1], W / 2, 990, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.75)", 9);
      }
      return;
    }
  }
}

  LFK.icon = icon; g.icon = icon;
  LFK.desktop = desktop; g.desktop = desktop;
  LFK.bands = bands; g.bands = bands;
  LFK.titles = titles; g.titles = titles;
  LFK.subtitles = subtitles; g.subtitles = subtitles;
  LFK.wrapSubMeasured = wrapSubMeasured; g.wrapSubMeasured = wrapSubMeasured;
  LFK.SUB_SAFE_X = SUB_SAFE_X; g.SUB_SAFE_X = SUB_SAFE_X;
  LFK.dock = dock; g.dock = dock;
  LFK.wallpaper = wallpaper; g.wallpaper = wallpaper;
})(globalThis);
