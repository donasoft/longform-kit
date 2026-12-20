(function (g) {
  const LFK = g.LFK;
  const c = LFK.c;
  const P = LFK.PALETTE;
  const {
    W, H, TAU, sin, cos, hypot, clamp, lerp, smoothstep, easeOutCubic, backOut,
    createRng, withAlpha, SANS, SAFE_TOP, SAFE_BOTTOM, group, at, opacity,
    gradient, box, oval, dot, path, line, shade, text, appear
  } = LFK;

  let paperCache = null;
  function buildPaper() {
    const cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    const g2 = cv.getContext("2d");
    g2.fillStyle = P.bg || "#FFFDF7";
    g2.fillRect(0, 0, W, H);
    // warm paper wash
    const wash = g2.createLinearGradient(0, 0, W, H);
    wash.addColorStop(0, withAlpha(P.paper || "#E9DBBE", 0.35));
    wash.addColorStop(0.5, withAlpha("#FFFDF7", 0.1));
    wash.addColorStop(1, withAlpha(P.paper || "#E9DBBE", 0.4));
    g2.fillStyle = wash; g2.fillRect(0, 0, W, H);
    // soft fold shadows
    g2.fillStyle = withAlpha(P.navy || "#183953", 0.04);
    g2.fillRect(0, 0, W * 0.08, H);
    g2.fillStyle = withAlpha(P.plum || "#231425", 0.035);
    g2.fillRect(W * 0.9, 0, W * 0.1, H);
    // halftone dots
    const rng = createRng(42);
    for (let y = 0; y < H; y += 7) {
      for (let x = (y / 7) % 2 === 0 ? 0 : 3.5; x < W; x += 7) {
        const a = 0.035 + rng() * 0.045;
        g2.fillStyle = withAlpha(P.ink || "#131313", a);
        g2.beginPath();
        g2.arc(x + rng() * 0.8, y + rng() * 0.8, 0.7 + rng() * 0.7, 0, TAU);
        g2.fill();
      }
    }
    // sparse larger dots
    for (let i = 0; i < 180; i++) {
      const x = rng() * W, y = rng() * H, r = 1 + rng() * 2.2;
      g2.fillStyle = withAlpha(P.ink || "#131313", 0.03 + rng() * 0.04);
      g2.beginPath(); g2.arc(x, y, r, 0, TAU); g2.fill();
    }
    return cv;
  }

  function paperBg() {
    if (!paperCache) paperCache = buildPaper();
    c.drawImage(paperCache, 0, 0);
  }

  function bands() {
    // top title safe band — cream with soft edge
    let g2 = c.createLinearGradient(0, 0, 0, SAFE_TOP + 10);
    g2.addColorStop(0, withAlpha(P.bg || "#FFFDF7", 0.98));
    g2.addColorStop(0.7, withAlpha(P.bg || "#FFFDF7", 0.92));
    g2.addColorStop(1, withAlpha(P.bg || "#FFFDF7", 0));
    c.fillStyle = g2; c.fillRect(0, 0, W, SAFE_TOP + 10);
    // bottom subtitle band — dark ink for white captions
    g2 = c.createLinearGradient(0, SAFE_BOTTOM - 20, 0, H);
    g2.addColorStop(0, withAlpha(P.ink || "#131313", 0));
    g2.addColorStop(0.35, withAlpha(P.ink || "#131313", 0.72));
    g2.addColorStop(1, withAlpha(P.ink || "#131313", 0.92));
    c.fillStyle = g2; c.fillRect(0, SAFE_BOTTOM - 20, W, H - SAFE_BOTTOM + 20);
  }

  function fitTitleSize(titleText, maxSize, minSize, maxW) {
    for (let size = maxSize; size >= minSize; size -= 2) {
      c.font = "800 " + size + "px " + SANS;
      if (c.measureText(titleText).width <= maxW) return size;
    }
    return minSize;
  }

  function titles(t, titleText) {
    if (!titleText) return;
    const maxW = W - 160;
    const size = fitTitleSize(String(titleText), 64, 40, maxW);
    text(titleText, W / 2, 88, size, P.ink || "#131313", 800, "center");
    // yellow underline accent — scale with measured title width
    c.font = "800 " + size + "px " + SANS;
    const tw = Math.min(520, Math.max(120, c.measureText(String(titleText)).width * 0.55));
    box(W / 2 - tw / 2, 126, tw, 8, 3, P.accent || "#FFDB26");
  }

  // Horizontal safe margin ~140px; max TWO lines; keep dark-band white caption style.
  const SUB_SAFE_X = 140;
  const SUB_MAX_W = () => W - SUB_SAFE_X * 2;

  function measureSub(txt, size) {
    c.font = "700 " + size + "px " + SANS;
    return c.measureText(txt).width;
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
    let c0 = cut;
    while (c0 > 8 && /[A-Za-z0-9]/.test(txt[c0 - 1]) && /[A-Za-z0-9]/.test(txt[c0])) c0--;
    if (c0 > 4) cut = c0;
    return [txt.slice(0, cut), txt.slice(cut)];
  }

  function wrapSubMeasuredRaw(txt) {
    const prefsHas = (ch) => ["，", "、", "；", "：", "。", " ", "—", "-", "·"].includes(ch);
    // Prefer 78 single / 72 double. Never emit 3 lines; shrink size until 2 lines fit.
    const maxW = SUB_MAX_W();
    if (measureSub(txt, 78) <= maxW) return { parts: [txt], size: 78 };
    for (const size of [72, 68, 64, 60]) {
      const [a, rest] = splitAtPref(txt, maxW, size);
      if (!rest) {
        if (measureSub(a, size) <= maxW) return { parts: [a], size };
        continue;
      }
      // If rest still too long, hard-split rest again but MERGE into exactly 2 lines
      // by moving the break earlier until BOTH fit.
      if (measureSub(rest, size) <= maxW && measureSub(a, size) <= maxW) {
        return { parts: [a, rest], size };
      }
      // Binary-search a cut so both halves fit at this size
      let lo = 4, hi = txt.length - 4, cut = Math.floor(txt.length / 2), ok = -1;
      while (lo <= hi) {
        const mid = (lo + hi) >> 1;
        // prefer nearby punctuation
        let m = mid;
        for (let d = 0; d < 12; d++) {
          if (mid - d >= 4 && prefsHas(txt[mid - d])) { m = mid - d + 1; break; }
          if (mid + d < txt.length - 4 && prefsHas(txt[mid + d])) { m = mid + d + 1; break; }
        }
        const L = txt.slice(0, m), R = txt.slice(m);
        const lOk = measureSub(L, size) <= maxW;
        const rOk = measureSub(R, size) <= maxW;
        if (lOk && rOk) { ok = m; lo = mid + 1; }
        else if (!lOk) hi = mid - 1;
        else lo = mid + 1;
      }
      if (ok > 0) return { parts: [txt.slice(0, ok), txt.slice(ok)], size };
    }
    // Never leave a line that is only punctuation (e.g. a trailing "。" alone on line 2):
    // rebalance to a roughly even split that keeps both lines within maxW.
    const orphan = (x) => x.replace(/[\s，。？！、；：…—·“”《》]/g, "").length === 0;
    for (const size of [72, 68, 64, 60, 56]) {
      let best = null;
      for (let m = 2; m < txt.length - 1; m++) {
        const L = txt.slice(0, m), R = txt.slice(m);
        if (orphan(L) || orphan(R)) continue;
        if (measureSub(L, size) > maxW || measureSub(R, size) > maxW) continue;
        let score = Math.abs(L.length - R.length);
        if (prefsHas(txt[m - 1]) || /[？！]/.test(txt[m - 1])) score -= 3;
        if (/[A-Za-z0-9]/.test(txt[m - 1]) && /[A-Za-z0-9]/.test(txt[m])) score += 20;
        if (!best || score < best.score) best = { m, score };
      }
      if (best) return { parts: [txt.slice(0, best.m), txt.slice(best.m)], size };
    }
    // Absolute fallback: 2 lines at 56 — still avoid mid-word cuts for English
    const size = 56;
    let mid = Math.floor(txt.length / 2);
    while (mid > 4 && /[A-Za-z0-9]/.test(txt[mid - 1]) && /[A-Za-z0-9]/.test(txt[mid])) mid--;
    return {
      parts: [txt.slice(0, mid).replace(/\s+$/, ""), txt.slice(mid).replace(/^\s+/, "")],
      size,
    };
  }

  function wrapSubMeasured(txt) {
    const r = wrapSubMeasuredRaw(txt);
    const orphan = (x) => x.replace(/[\s，。？！、；：…—·“”《》]/g, "").length === 0;
    if (r.parts.length > 1 && r.parts.some(orphan)) {
      return { parts: [txt], size: Math.min(r.size, 60) };
    }
    return r;
  }

  function subtitles(t, subs) {
    for (let i = 0; i < subs.length; i++) {
      const [a, b, txt] = subs[i];
      if (t >= a && (t < b || (i === subs.length - 1 && t >= b))) {
        const { parts, size } = wrapSubMeasured(String(txt || ""));
        // Match original dark-band caption look: white fill + soft black halo, 1 or 2 lines only
        if (parts.length === 1) {
          text(parts[0], W / 2, 968, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.55)", 8);
        } else {
          text(parts[0], W / 2, 922, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.55)", 8);
          text(parts[1], W / 2, 1004, size, "#FFFFFF", 700, "center", "rgba(0,0,0,.55)", 8);
        }
        return;
      }
    }
  }

  LFK.paperBg = paperBg; g.paperBg = paperBg;
  LFK.bands = bands; g.bands = bands;
  LFK.titles = titles; g.titles = titles;
  LFK.subtitles = subtitles; g.subtitles = subtitles;
  LFK.wrapSubMeasured = wrapSubMeasured; g.wrapSubMeasured = wrapSubMeasured;
  LFK.SUB_SAFE_X = SUB_SAFE_X; g.SUB_SAFE_X = SUB_SAFE_X;
})(globalThis);
