/**
 * Interactive SVG OKF DAG Concept Mastery Heatmap & BKT Quiz Widget (Features F1, F2, F5, F6, F8)
 * ===============================================================================================
 * Zero heavy dependencies: renders clean layered directed acyclic graphs cleanly on both
 * student.html (personalized mastery + click-to-drill weakest ancestor) and faculty.html
 * (class-level concept heatmap + intervention outcome loop).
 */
(function () {
  function statusColor(status) {
    if (status === "MASTERED") return { fill: "#dcfce7", stroke: "#16a34a", text: "#14532d" };
    if (status === "LEARNING") return { fill: "#fef3c7", stroke: "#d97706", text: "#78350f" };
    return { fill: "#fee2e2", stroke: "#dc2626", text: "#7f1d1d" };
  }

  window.pacdRenderDAGHeatmap = function (containerId, payload, options) {
    const el = document.getElementById(containerId);
    if (!el || !payload || !Array.isArray(payload.nodes) || payload.nodes.length === 0) {
      if (el) el.innerHTML = `<div style="padding:1rem;color:#71717a;font-size:12px;">No DAG nodes loaded yet.</div>`;
      return;
    }
    const opts = options || {};
    const nodes = payload.nodes;
    const edges = payload.edges || [];

    // Group nodes by topological depth layer
    const byLayer = {};
    let maxLayer = 0;
    nodes.forEach((n) => {
      const l = n.layer || 0;
      if (l > maxLayer) maxLayer = l;
      if (!byLayer[l]) byLayer[l] = [];
      byLayer[l].push(n);
    });

    const nodeW = 148;
    const nodeH = 54;
    const colGap = 185;
    const rowGap = 72;
    const maxRows = Math.max(1, ...Object.values(byLayer).map((arr) => arr.length));
    const svgW = Math.max(680, (maxLayer + 1) * colGap + 40);
    const svgH = Math.max(220, maxRows * rowGap + 30);

    const coords = {};
    Object.keys(byLayer).forEach((lStr) => {
      const l = parseInt(lStr, 10);
      const col = byLayer[lStr];
      const yOffset = Math.max(16, (svgH - col.length * rowGap) / 2);
      col.forEach((n, idx) => {
        coords[n.id] = {
          x: 20 + l * colGap,
          y: yOffset + idx * rowGap,
          cx: 20 + l * colGap + nodeW / 2,
          cy: yOffset + idx * rowGap + nodeH / 2,
        };
      });
    });

    const edgeSvg = edges
      .map((e) => {
        const s = coords[e.source];
        const t = coords[e.target];
        if (!s || !t) return "";
        const hi = !!e.on_target_path;
        return `<line x1="${s.x + nodeW}" y1="${s.cy}" x2="${t.x}" y2="${t.cy}" stroke="${hi ? "#2563eb" : "#cbd5e1"}" stroke-width="${hi ? "2.2" : "1.2"}" marker-end="url(#dag-arrow-${hi ? "hi" : "norm"})" />`;
      })
      .join("");

    const nodeSvg = nodes
      .map((n) => {
        const p = coords[n.id];
        const col = statusColor(n.status);
        const label = (n.name || n.id).length > 20 ? (n.name || n.id).slice(0, 19) + "…" : (n.name || n.id);
        const pct = n.mastery_pct != null ? `${n.mastery_pct}%` : `${Math.round((n.p_mastery || 0.35) * 100)}%`;
        const clickable = typeof opts.onNodeClick === "function" ? `style="cursor:pointer;" onclick="window.__pacdDagNodeClick('${containerId}','${n.id}')"` : "";
        const ring = n.is_target ? `stroke-dasharray="4 2"` : "";
        return `
          <g ${clickable}>
            <title>${n.name} (${n.id}) | Mastery: ${pct} (${n.status}) | Bloom: ${n.bloom}</title>
            <rect x="${p.x}" y="${p.y}" rx="9" ry="9" width="${nodeW}" height="${nodeH}" fill="${col.fill}" stroke="${col.stroke}" stroke-width="${n.is_target ? "2.5" : "1.5"}" ${ring} />
            <text x="${p.x + 8}" y="${p.y + 19}" font-size="11" font-weight="700" fill="${col.text}">${label}</text>
            <text x="${p.x + 8}" y="${p.y + 36}" font-size="10" fill="${col.text}">${n.id} &bull; ${pct}</text>
            <text x="${p.x + 8}" y="${p.y + 48}" font-size="9" fill="#475569">${n.status}${n.is_target ? " (TARGET)" : ""}</text>
          </g>
        `;
      })
      .join("");

    if (!window.__pacdDagCallbacks) window.__pacdDagCallbacks = {};
    if (typeof opts.onNodeClick === "function") {
      window.__pacdDagCallbacks[containerId] = opts.onNodeClick;
      window.__pacdDagNodeClick = function (cid, nodeId) {
        if (window.__pacdDagCallbacks[cid]) window.__pacdDagCallbacks[cid](nodeId);
      };
    }

    el.innerHTML = `
      <div style="overflow-x:auto; border:1px solid #e4e4e7; border-radius:10px; background:#ffffff; padding:8px;">
        <svg width="${svgW}" height="${svgH}" viewBox="0 0 ${svgW} ${svgH}" style="display:block;min-width:${svgW}px;">
          <defs>
            <marker id="dag-arrow-norm" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8"/>
            </marker>
            <marker id="dag-arrow-hi" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563eb"/>
            </marker>
          </defs>
          ${edgeSvg}
          ${nodeSvg}
        </svg>
      </div>
    `;
  };
})();
