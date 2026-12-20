/* component: layout-center — 窗口内容区居中排布
 * 规则：窗口内容区里，当前已经出现的一组元素，水平、垂直都居中。
 * 逐个出现时，已出现的这一组也居中；新元素出现时，旧元素随新元素的出现进度平滑挪到新位置。
 * 坐标都是窗口局部坐标（windowAt 的 draw 回调内）。
 */
(function (g) {
  const LFK = g.LFK;
  const { clamp, lerp, smoothstep } = LFK;
  const TITLEBAR_H = 59;

  // 窗口内容区：标题栏以下到窗口底边
  function windowContent(w, h, pad) {
    pad = pad || {};
    const l = pad.left || 0, r = pad.right || 0, t = pad.top || 0, b = pad.bottom || 0;
    return { x: l, y: TITLEBAR_H + t, w: w - l - r, h: (h - TITLEBAR_H) - t - b };
  }

  // 前缀排布：把 count 个槽位（主轴尺寸 main）作为一组，沿主轴在区域内居中。返回每个槽位中心。
  function prefixCenters(main, gap, start, size, count) {
    let total = 0;
    for (let i = 0; i < count; i++) total += main[i];
    total += gap * Math.max(0, count - 1);
    let p = start + (size - total) / 2;
    const out = [];
    for (let i = 0; i < count; i++) { out.push(p + main[i] / 2); p += main[i] + gap; }
    return out;
  }

  // 新槽位出现进度：用线性时间 u（appear 返回的 u）；没有 u 时退回透明度 a
  function prog(p) {
    if (!p) return 0;
    if (typeof p === 'number') return clamp(p);
    if (p.u != null) return clamp(p.u);
    return clamp(p.a || 0);
  }

  /*
   * centerLayout(area, rows, opts)
   * rows: [{ h, gap?, items: [{ w, h?, p }] }]   p 为 appear() 结果、0..1 数字或布尔
   * opts: { rowGap }
   * 返回 rows 同结构：每行 { cy, h, visible, items:[{ cx, cy, vis }] }，坐标为槽位中心。
   * 行内：已出现的项作为一排水平居中。
   * 行间：已出现的行作为一个整体垂直居中。
   */
  function centerLayout(area, rows, opts) {
    opts = opts || {};
    const rowGap = opts.rowGap == null ? 36 : opts.rowGap;
    const rowVis = rows.map(r => r.items.map(it => (typeof it.p === 'boolean' ? (it.p ? 1 : 0) : prog(it.p))));
    const rowOn = rowVis.map(v => v.some(x => x > 0));
    // 行的出现进度 = 该行第一个出现项的进度
    const rowProg = rows.map((r, ri) => (rowOn[ri] ? Math.max(...rowVis[ri]) : 0));
    const rowH = rows.map(r => r.h != null ? r.h : Math.max(...r.items.map(it => it.h || 0)));

    // 垂直：按行出现顺序（数组顺序）做前缀排布并插值
    let m = 0;
    rows.forEach((r, ri) => { if (rowOn[ri]) m = ri + 1; });
    const cy = new Array(rows.length).fill(null);
    if (m > 0) {
      const cur = prefixCenters(rowH, rowGap, area.y, area.h, m);
      const prev = m > 1 ? prefixCenters(rowH, rowGap, area.y, area.h, m - 1) : null;
      const e = smoothstep(0, 1, rowProg[m - 1]);
      for (let i = 0; i < m; i++) cy[i] = (i < m - 1 && prev) ? lerp(prev[i], cur[i], e) : cur[i];
    }

    return rows.map((r, ri) => {
      const gap = r.gap == null ? 32 : r.gap;
      const vis = rowVis[ri];
      let k = 0;
      vis.forEach((v, i) => { if (v > 0) k = i + 1; });
      const cx = new Array(r.items.length).fill(null);
      if (k > 0) {
        const widths = r.items.map(it => it.w);
        const cur = prefixCenters(widths, gap, area.x, area.w, k);
        const prev = k > 1 ? prefixCenters(widths, gap, area.x, area.w, k - 1) : null;
        const e = smoothstep(0, 1, vis[k - 1]);
        for (let i = 0; i < k; i++) cx[i] = (i < k - 1 && prev) ? lerp(prev[i], cur[i], e) : cur[i];
      }
      // 行尚未出现时，给出它将来出现后的目标位置，便于需要预留位置的元件
      return {
        cy: cy[ri], h: rowH[ri], visible: rowOn[ri],
        items: r.items.map((it, i) => ({ cx: cx[i], cy: cy[ri], vis: vis[i] > 0 }))
      };
    });
  }

  // 单排：centerRow(area, items, gap)
  function centerRow(area, items, gap) {
    return centerLayout(area, [{ gap, items }], {})[0];
  }
  // 单列：centerColumn(area, items, gap)，items 用 h 表示高度，w 可选
  function centerColumn(area, items, gap) {
    const rows = items.map(it => ({ h: it.h, items: [{ w: it.w || 0, p: it.p }] }));
    return centerLayout(area, rows, { rowGap: gap }).map((r, i) => ({ cx: r.items[0].cx, cy: r.cy, vis: r.visible }));
  }

  LFK.windowContent = windowContent; g.windowContent = windowContent;
  LFK.centerLayout = centerLayout; g.centerLayout = centerLayout;
  LFK.centerRow = centerRow; g.centerRow = centerRow;
  LFK.centerColumn = centerColumn; g.centerColumn = centerColumn;
})(globalThis);
