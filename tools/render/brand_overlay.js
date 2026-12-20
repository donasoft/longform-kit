/* LFK brand overlay — 由 tools/render/cli.py 在启用品牌配置时追加到渲染 HTML 末尾。
   开头章：右上角（或指定角落）轻角标；结尾章：旁白与片尾定格之后追加品牌落版卡。
   只在原 window.render 画完之后叠加，不改分镜代码。 */
(function (g) {
  const B = g.__LFK_BRAND__;
  if (!B || typeof g.render !== "function") return;
  const cv = document.getElementById("cv");
  const c = cv.getContext("2d");
  const W = cv.width, H = cv.height;
  const PORTRAIT = H > W;
  const U = Math.min(W, H) / 1080; // 以短边为基准缩放
  const P = (g.LFK && g.LFK.PALETTE) || {};
  const SANS = '"Noto Sans CJK SC","Noto Sans SC",sans-serif';
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const smooth = (a, b, t) => { const u = clamp((t - a) / (b - a)); return u * u * (3 - 2 * u); };

  function rgb(hex) {
    let s = String(hex || "").trim();
    const m = s.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    if (m) return [+m[1], +m[2], +m[3]];
    s = s.replace("#", "");
    if (s.length === 3) s = s.split("").map(ch => ch + ch).join("");
    const n = parseInt(s.slice(0, 6), 16);
    if (!isFinite(n)) return [128, 128, 128];
    return [n >> 16, (n >> 8) & 255, n & 255];
  }
  function lum(hex) { const [r, gg, b] = rgb(hex); return (0.2126 * r + 0.7152 * gg + 0.0722 * b) / 255; }
  function rgba(hex, a) { const [r, gg, b] = rgb(hex); return "rgba(" + r + "," + gg + "," + b + "," + a + ")"; }
  function mix(h1, h2, u) {
    const a = rgb(h1), b = rgb(h2);
    return "rgb(" + a.map((v, i) => Math.round(v + (b[i] - v) * u)).join(",") + ")";
  }

  // 从一个像素块估计颜色（取中位附近的均值），用于判断画风底色明暗
  function sampleColor(x, y, w, h) {
    try {
      const d = c.getImageData(Math.max(0, x | 0), Math.max(0, y | 0), Math.max(1, w | 0), Math.max(1, h | 0)).data;
      let r = 0, gg = 0, b = 0, n = 0;
      for (let i = 0; i < d.length; i += 16) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; n++; }
      return n ? "rgb(" + Math.round(r / n) + "," + Math.round(gg / n) + "," + Math.round(b / n) + ")" : null;
    } catch (e) { return null; }
  }

  function font(size, weight) { c.font = weight + " " + size + "px " + SANS; }
  function tw(str, size, weight) { font(size, weight); return c.measureText(str).width; }
  function drawText(str, x, y, size, color, weight, align) {
    font(size, weight); c.textAlign = align || "center"; c.textBaseline = "middle";
    c.fillStyle = color; c.fillText(str, x, y);
  }
  function roundRect(x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }
  function fitSize(str, size, weight, maxW, minSize) {
    let s = size;
    while (s > minSize && tw(str, s, weight) > maxW) s -= 1;
    return s;
  }
  function wrapLines(str, size, weight, maxW, maxLines) {
    str = String(str || "");
    if (tw(str, size, weight) <= maxW) return [str];
    const prefs = ["，", "、", "；", "：", "。", " ", "·", "？", "！"];
    let best = -1;
    for (let i = 0; i < str.length - 1; i++) {
      if (prefs.includes(str[i]) && tw(str.slice(0, i + 1), size, weight) <= maxW) best = i;
    }
    let cut;
    if (best >= 2) cut = best + 1;
    else {
      cut = str.length;
      while (cut > 1 && tw(str.slice(0, cut), size, weight) > maxW) cut--;
    }
    const lines = [str.slice(0, cut), str.slice(cut)];
    if (maxLines <= 2) return lines;
    return lines;
  }

  // 头像：有图用圆形裁切图；没有则用名称首字圆形徽章
  let avatarImg = null;
  function drawAvatar(cx, cy, r, ring, ringW, initialBg, initialFg) {
    c.save();
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.closePath();
    if (avatarImg && avatarImg.naturalWidth) {
      c.save(); c.clip();
      const iw = avatarImg.naturalWidth, ih = avatarImg.naturalHeight;
      const s = Math.max((2 * r) / iw, (2 * r) / ih);
      c.drawImage(avatarImg, cx - iw * s / 2, cy - ih * s / 2, iw * s, ih * s);
      c.restore();
    } else {
      c.fillStyle = initialBg; c.fill();
      const ch = String(B.name || B.handle || "●").replace(/^@/, "").trim().charAt(0) || "●";
      drawText(ch, cx, cy + r * 0.04, r * 1.05, initialFg, 800);
    }
    c.restore();
    if (ring) {
      c.beginPath(); c.arc(cx, cy, r + ringW / 2, 0, Math.PI * 2);
      c.strokeStyle = ring; c.lineWidth = ringW; c.stroke();
    }
  }

  // ---------------- 开头轻角标 ----------------
  function drawBadge() {
    const name = String(B.name || "").trim();
    const handle = String(B.handle || "").trim();
    if (!name && !handle) return;
    const pos = (B.intro_badge && B.intro_badge.position) || "top-right";
    const h = 62 * U, pad = 7 * U, av = h - pad * 2, gap = 10 * U;
    const nameSize = 25 * U, handleSize = 19 * U;
    const nameW = name ? tw(name, nameSize, 700) : 0;
    const handleW = handle ? tw(handle, handleSize, 500) : 0;
    const textW = Math.max(nameW, handleW);
    const w = pad + av + gap + textW + 18 * U;
    const margin = 30 * U;

    // 标题文字范围（顶部标题带，居中）
    const title = String(B.title || "");
    const titleW = title ? tw(title, 64 * U * (PORTRAIT ? 0.9 : 1), 800) : 0;
    const tL = W / 2 - titleW / 2 - 24 * U, tR = W / 2 + titleW / 2 + 24 * U;

    let x = pos.endsWith("left") ? margin : W - margin - w;
    let y = 20 * U;
    const overlapsTitle = x < tR && x + w > tL;
    if (overlapsTitle && !PORTRAIT) {
      // 横屏：与居中标题同一行会冲突时，改放到画面顶部边缘、标题文字上方的窄条里（标题字形顶端约在 57px 以下）
      y = 4 * U;
    } else if (overlapsTitle) {
      // 竖屏：顶部窄条放不下，改放到标题带下沿与标题文字之间偏下、仍在标题带内的角落（约 y=146–204），不压标题也不进主体区
      y = 146 * U;
    }
    if (pos.startsWith("bottom")) {
      y = H - margin - h - (PORTRAIT ? 0 : 0);
      // 底部有字幕带，放到字幕带上方
      y = (PORTRAIT ? H * 0.86 : 852) - h - 14 * U;
    }

    // 角标底下的底色明暗
    const bgc = sampleColor(x, y, w, h) || P.title_band || P.bg || "#FFFFFF";
    const dark = lum(bgc) < 0.5;
    const pillBg = dark ? "rgba(255,255,255,0.14)" : "rgba(255,255,255,0.72)";
    const pillStroke = dark ? "rgba(255,255,255,0.30)" : "rgba(0,0,0,0.16)";
    const nameColor = dark ? "rgba(255,255,255,0.95)" : rgba(P.ink || P.text_dark || "#1B1B1B", 0.92);
    const handleColor = dark ? "rgba(255,255,255,0.70)" : rgba(P.ink || P.text_dark || "#1B1B1B", 0.62);
    const accent = P.accent || "#FFB020";

    c.save();
    c.globalAlpha = 0.92;
    roundRect(x, y, w, h, h / 2);
    c.fillStyle = pillBg; c.fill();
    c.lineWidth = 1.5 * U; c.strokeStyle = pillStroke; c.stroke();
    const acx = x + pad + av / 2, acy = y + h / 2;
    drawAvatar(acx, acy, av / 2, accent, 2.5 * U, accent, lum(accent) > 0.6 ? "#1B1B1B" : "#FFFFFF");
    const tx = x + pad + av + gap;
    if (name && handle) {
      drawText(name, tx, y + h * 0.36, nameSize, nameColor, 700, "left");
      drawText(handle, tx, y + h * 0.70, handleSize, handleColor, 500, "left");
    } else {
      drawText(name || handle, tx, y + h / 2, nameSize, nameColor, 700, "left");
    }
    c.restore();
  }

  // ---------------- 结尾品牌落版卡 ----------------
  function drawOutro(t) {
    const start = Number(B.outro_start);
    const alpha = smooth(start, start + 0.6, t);
    if (alpha <= 0) return;
    const rise = (1 - smooth(start, start + 0.8, t)) * 26 * U;

    // 画风底色：取主体区边缘像素，取不到时用色板
    const sampled = sampleColor(W * 0.02, H * 0.45, W * 0.03, H * 0.1);
    const bg = P.bg || sampled || "#FFFFFF";
    const dark = lum(bg) < 0.5;
    const accent = P.accent || "#FFB020";
    const accent2 = P.accent2 || P.highlight || accent;
    const fg = dark ? (P.fg && lum(P.fg) > 0.6 ? P.fg : "#F8F5FF") : (P.ink || P.text_dark || "#1B1B1B");
    const sub = dark ? rgba(fg, 0.78) : rgba(fg, 0.72);

    c.save();
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.globalAlpha = alpha;
    // 背景：画风底色 + 轻微中心光
    c.fillStyle = bg; c.fillRect(0, 0, W, H);
    const grd = c.createRadialGradient(W / 2, H * 0.46, 0, W / 2, H * 0.46, Math.hypot(W, H) * 0.55);
    grd.addColorStop(0, rgba(accent, dark ? 0.16 : 0.14));
    grd.addColorStop(1, rgba(accent, 0));
    c.fillStyle = grd; c.fillRect(0, 0, W, H);

    const name = String(B.name || "").trim();
    const handle = String(B.handle || "").trim();
    const tagline = String(B.tagline || "").trim();
    const cta = String(B.cta || "").trim();
    const maxTextW = PORTRAIT ? W - 140 * U : Math.min(W - 320 * U, 1400 * U);

    // 尺寸
    const avR = (PORTRAIT ? 150 : 128) * U;
    const nameSize = fitSize(name, (PORTRAIT ? 92 : 88) * U, 800, maxTextW, 40 * U);
    let tagSize = (PORTRAIT ? 44 : 42) * U;
    let tagLines = tagline ? wrapLines(tagline, tagSize, 500, maxTextW, 2) : [];
    if (tagLines.length > 1) {
      tagSize = (PORTRAIT ? 40 : 38) * U;
      tagLines = wrapLines(tagline, tagSize, 500, maxTextW, 2);
      // 第二行仍超宽则整体缩小
      while (tagLines.some(l => tw(l, tagSize, 500) > maxTextW) && tagSize > 24 * U) tagSize -= 1;
    }
    const showHandleUnderName = handle && !(cta && cta.includes(handle));
    const handleSize = (PORTRAIT ? 40 : 36) * U;
    let ctaSize = (PORTRAIT ? 40 : 38) * U;
    const ctaPadX = 44 * U;
    while (cta && tw(cta, ctaSize, 700) + ctaPadX * 2 > maxTextW && ctaSize > 22 * U) ctaSize -= 1;
    const ctaH = ctaSize * 2.1;

    // 纵向排布并整体居中
    const gapAv = (PORTRAIT ? 56 : 44) * U;
    const gapName = (PORTRAIT ? 30 : 22) * U;
    const gapTag = (PORTRAIT ? 64 : 52) * U;
    let blockH = avR * 2 + gapAv + nameSize * 1.15;
    if (showHandleUnderName) blockH += gapName + handleSize * 1.1;
    if (tagLines.length) blockH += gapName + tagLines.length * tagSize * 1.4;
    if (cta) blockH += gapTag + ctaH;
    let y = H / 2 - blockH / 2 + rise + (PORTRAIT ? -20 * U : 0);
    const cx = W / 2;

    drawAvatar(cx, y + avR, avR, accent, 7 * U, accent, lum(accent) > 0.6 ? "#1B1B1B" : "#FFFFFF");
    y += avR * 2 + gapAv;
    if (name) { drawText(name, cx, y + nameSize * 0.575, nameSize, fg, 800); }
    y += nameSize * 1.15;
    if (showHandleUnderName) {
      y += gapName;
      drawText(handle, cx, y + handleSize * 0.55, handleSize, sub, 500);
      y += handleSize * 1.1;
    }
    if (tagLines.length) {
      y += gapName;
      tagLines.forEach((ln, i) => {
        drawText(ln, cx, y + tagSize * 0.7 + i * tagSize * 1.4, tagSize, sub, 500);
      });
      y += tagLines.length * tagSize * 1.4;
    }
    if (cta) {
      y += gapTag;
      const cw = tw(cta, ctaSize, 700) + ctaPadX * 2;
      const ctaBg = accent;
      const ctaFg = lum(accent) > 0.55 ? (dark ? "#1B1B1B" : (P.ink || "#1B1B1B")) : "#FFFFFF";
      c.save();
      c.shadowColor = "rgba(0,0,0,0.18)"; c.shadowBlur = 18 * U; c.shadowOffsetY = 6 * U;
      roundRect(cx - cw / 2, y, cw, ctaH, ctaH / 2);
      c.fillStyle = ctaBg; c.fill();
      c.restore();
      drawText(cta, cx, y + ctaH / 2, ctaSize, ctaFg, 700);
      // 胶囊上方一条短强调线，呼应画风强调色
      void accent2;
    }
    c.restore();
  }

  const orig = g.render;
  g.render = function (t) {
    const r = orig.apply(this, arguments);
    try {
      if (B.badge) drawBadge();
      if (B.outro && isFinite(Number(B.outro_start)) && t >= Number(B.outro_start)) drawOutro(t);
    } catch (e) {
      console.error("LFK brand overlay error: " + (e && e.message));
      throw e;
    }
    return r;
  };

  const prevReady = Promise.resolve(g.ready);
  g.ready = prevReady.then(() => new Promise(resolve => {
    const fonts = Promise.all([
      document.fonts.load('500 20px "Noto Sans CJK SC"'),
      document.fonts.load('800 90px "Noto Sans CJK SC"'),
    ]).catch(() => null);
    let imgP = Promise.resolve();
    if (B.avatar) {
      imgP = new Promise(res => {
        const im = new Image();
        im.onload = () => { avatarImg = im; res(); };
        im.onerror = () => { avatarImg = null; res(); };
        im.src = B.avatar;
      });
    }
    Promise.all([fonts, imgP]).then(() => resolve(true));
  }));
})(globalThis);
