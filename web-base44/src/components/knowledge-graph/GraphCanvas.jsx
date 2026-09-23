import React, { useMemo, useRef, useState, useEffect, useCallback } from "react";
import { ZoomIn, ZoomOut, Maximize, RotateCcw } from "lucide-react";
import {
  nodes, relationships, nodeById, buildLayout, getNodeInfo,
} from "@/data/pharmaGraphData";
import { associationRules, filterRules, rulesInvolvingProduct, ruleMetrics, productLabel } from "@/data/associationRules";
import { toFa } from "@/data/demoData";
import RuleOverlay from "@/components/knowledge-graph/RuleOverlay";

const NODE_R = { category: 30, class: 20, generic: 11, product: 6 };
const STROKE_BY_TYPE = {
  category_class: { color: null, width: 1.4, base: 0.5, dash: null },
  class_generic: { color: null, width: 1.2, base: 0.45, dash: null },
  generic_product: { color: null, width: 1.2, base: 0.5, dash: null },
  same_active_ingredient: { color: "#94a3b8", width: 1, base: 0.16, dash: "5 4" },
  different_dosage_form: { color: "#f59e0b", width: 1.2, base: 0.5, dash: "1 4" },
};

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

export default function GraphCanvas({
  searchQuery, hiddenTypes, selectedId, onSelect,
  mode = "structure", ruleFilters, selectedRuleId, onSelectRule,
}) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const [size, setSize] = useState({ w: 900, h: 600 });
  const [positions, setPositions] = useState(() => buildLayout());
  const [zoom, setZoom] = useState(0.6);
  const [pan, setPan] = useState({ x: 450, y: 300 });
  const [hover, setHover] = useState(null);
  const [hoveredRule, setHoveredRule] = useState(null);
  const [hoverPos, setHoverPos] = useState({ x: 0, y: 0 });
  const dragRef = useRef(null);
  const movedRef = useRef(false);
  const didFit = useRef(false);

  const ruleActive = mode === "rules" || mode === "both";
  const fadeFactor = mode === "rules" ? 0.1 : mode === "both" ? 0.3 : 1;

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const update = () => {
      const r = el.getBoundingClientRect();
      setSize({ w: r.width, h: r.height });
      if (!didFit.current && r.width > 0 && r.height > 0) {
        didFit.current = true;
        fitToScreen({ w: r.width, h: r.height });
      }
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const handler = (e) => {
      e.preventDefault();
      const rect = el.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const factor = Math.exp(-e.deltaY * 0.0012);
      setZoom((z) => {
        const nz = clamp(z * factor, 0.3, 3);
        setPan((p) => ({ x: sx - (sx - p.x) * (nz / z), y: sy - (sy - p.y) * (nz / z) }));
        return nz;
      });
    };
    el.addEventListener("wheel", handler, { passive: false });
    return () => el.removeEventListener("wheel", handler);
  }, []);

  const hidden = useMemo(() => new Set(hiddenTypes), [hiddenTypes]);
  const visibleEdges = useMemo(() => relationships.filter((e) => !hidden.has(e.type)), [hidden]);
  const filteredRules = useMemo(() => filterRules(associationRules, ruleFilters || {}), [ruleFilters]);

  const { activeNodes, activeEdges } = useMemo(() => {
    const aN = new Set();
    const aE = new Set();
    if (selectedId) {
      aN.add(selectedId);
      visibleEdges.forEach((e) => {
        if (e.source === selectedId || e.target === selectedId) {
          aE.add(e.id);
          aN.add(e.source);
          aN.add(e.target);
        }
      });
    }
    return { activeNodes: aN, activeEdges: aE };
  }, [selectedId, visibleEdges]);

  // Rule highlight: selected rule, or rules involving the selected product (when in rule mode).
  const highlightedRuleIds = useMemo(() => {
    if (selectedRuleId) return new Set([selectedRuleId]);
    if (ruleActive && selectedId && nodeById[selectedId]?.type === "product") {
      return new Set(rulesInvolvingProduct(filteredRules, selectedId).map((r) => r.id));
    }
    return new Set();
  }, [selectedRuleId, ruleActive, selectedId, filteredRules]);

  const ruleProductSet = useMemo(() => {
    const s = new Set();
    highlightedRuleIds.forEach((rid) => {
      const r = filteredRules.find((x) => x.id === rid);
      if (r) {
        r.antecedents.forEach((id) => s.add(id));
        r.consequents.forEach((id) => s.add(id));
      }
    });
    return s;
  }, [highlightedRuleIds, filteredRules]);

  // Rule node positions: midpoint between antecedent centroid and consequent centroid + jitter.
  const rulePositions = useMemo(() => {
    const out = {};
    filteredRules.forEach((r, idx) => {
      const ants = r.antecedents.map((id) => positions[id]).filter(Boolean);
      const cons = r.consequents.map((id) => positions[id]).filter(Boolean);
      if (!ants.length || !cons.length) return;
      const ac = ants.reduce((s, p) => ({ x: s.x + p.x, y: s.y + p.y }), { x: 0, y: 0 });
      ac.x /= ants.length; ac.y /= ants.length;
      const cc = cons.reduce((s, p) => ({ x: s.x + p.x, y: s.y + p.y }), { x: 0, y: 0 });
      cc.x /= cons.length; cc.y /= cons.length;
      const mx = (ac.x + cc.x) / 2;
      const my = (ac.y + cc.y) / 2;
      const jx = (idx % 3) * 18 - 18;
      const jy = (idx % 2 ? 1 : -1) * ((idx * 11) % 26);
      out[r.id] = { x: mx + jx, y: my + jy };
    });
    return out;
  }, [filteredRules, positions]);

  const q = searchQuery.trim().toLowerCase();
  const nodeMatches = useCallback((n) => {
    if (!q) return true;
    const info = getNodeInfo(n.id);
    return n.label.toLowerCase().includes(q) || (info?.nameFa || "").includes(q) || (info?.nameEn || "").toLowerCase().includes(q) || (info?.brandName || "").toLowerCase().includes(q);
  }, [q]);

  const hasFocus = !!selectedId || !!q;
  const ruleFocus = highlightedRuleIds.size > 0;

  const onPointerDown = (e) => {
    if (e.target.dataset && e.target.dataset.node) return;
    const rect = svgRef.current.getBoundingClientRect();
    dragRef.current = { mode: "pan", sx: e.clientX - rect.left, sy: e.clientY - rect.top, pan: { ...pan } };
    movedRef.current = false;
    svgRef.current.setPointerCapture(e.pointerId);
  };
  const onNodePointerDown = (e, id) => {
    e.stopPropagation();
    const rect = svgRef.current.getBoundingClientRect();
    dragRef.current = { mode: "node", id, sx: e.clientX - rect.left, sy: e.clientY - rect.top, start: { ...positions[id] } };
    movedRef.current = false;
    svgRef.current.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    setHoverPos({ x: sx, y: sy });
    const d = dragRef.current;
    if (!d) return;
    if (Math.abs(sx - d.sx) > 3 || Math.abs(sy - d.sy) > 3) movedRef.current = true;
    if (d.mode === "pan") {
      setPan({ x: d.pan.x + (sx - d.sx), y: d.pan.y + (sy - d.sy) });
    } else if (d.mode === "node") {
      const dx = (sx - d.sx) / zoom;
      const dy = (sy - d.sy) / zoom;
      setPositions((prev) => ({ ...prev, [d.id]: { x: d.start.x + dx, y: d.start.y + dy } }));
    }
  };
  const endDrag = (e) => {
    dragRef.current = null;
    if (svgRef.current && e?.pointerId != null) {
      try { svgRef.current.releasePointerCapture(e.pointerId); } catch (_) {}
    }
  };

  const fitToScreen = (sz = size) => {
    const xs = Object.values(positions).map((p) => p.x);
    const ys = Object.values(positions).map((p) => p.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs);
    const minY = Math.min(...ys), maxY = Math.max(...ys);
    const pad = 120;
    const bw = maxX - minX + pad * 2;
    const bh = maxY - minY + pad * 2;
    const z = clamp(Math.min(sz.w / bw, sz.h / bh), 0.2, 1.2);
    setZoom(z);
    setPan({ x: sz.w / 2 - ((minX + maxX) / 2) * z, y: sz.h / 2 - ((minY + maxY) / 2) * z });
  };
  const resetView = () => {
    onSelect?.(null);
    onSelectRule?.(null);
    setPositions(buildLayout());
    setHover(null);
    setHoveredRule(null);
    fitToScreen();
  };
  const zoomBy = (f) => {
    const cx = size.w / 2, cy = size.h / 2;
    const nz = clamp(zoom * f, 0.2, 3);
    setPan({ x: cx - (cx - pan.x) * (nz / zoom), y: cy - (cy - pan.y) * (nz / zoom) });
    setZoom(nz);
  };

  const hoverInfo = useMemo(() => (hover ? getNodeInfo(hover) : null), [hover]);
  const hoverRuleInfo = useMemo(() => (hoveredRule ? associationRules.find((r) => r.id === hoveredRule) : null), [hoveredRule]);
  const transform = `translate(${pan.x} ${pan.y}) scale(${zoom})`;

  const isEdgeActive = (e) => !selectedId ? false : activeEdges.has(e.id);
  const isNodeActive = (id) => {
    if (selectedId) return activeNodes.has(id);
    if (q) return nodeMatches(nodeById[id]);
    return true;
  };

  // Per-node opacity, integrating the rule overlay focus.
  const nodeOpacity = (n) => {
    if (!ruleActive) {
      const active = isNodeActive(n.id);
      return active ? 1 : hasFocus ? 0.1 : 1;
    }
    if (ruleFocus) {
      if (ruleProductSet.has(n.id) || selectedId === n.id) return 1;
      return fadeFactor;
    }
    return fadeFactor;
  };
  const edgeOpacity = (e) => {
    if (!ruleActive) {
      const active = isEdgeActive(e);
      return active ? 0.95 : hasFocus ? 0.04 : STROKE_BY_TYPE[e.type].base;
    }
    return fadeFactor;
  };
  const nodeShowLabel = (n) => {
    const base = n.type === "category" || n.type === "class" || isNodeActive(n.id) || hover === n.id;
    if (!ruleActive) return base;
    return base || ruleProductSet.has(n.id) || selectedId === n.id;
  };

  return (
    <div ref={containerRef} className="relative min-h-[420px] flex-1 overflow-hidden rounded-2xl border border-border bg-card shadow-soft lg:min-h-0">
      {/* زوم کنترل‌ها */}
      <div className="absolute left-3 top-3 z-20 flex flex-col gap-1 rounded-xl border border-border bg-card/90 p-1 shadow-soft backdrop-blur">
        <button onClick={() => zoomBy(1.25)} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="بزرگ‌نمایی"><ZoomIn className="h-4 w-4" /></button>
        <button onClick={() => zoomBy(1 / 1.25)} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="کوچک‌نمایی"><ZoomOut className="h-4 w-4" /></button>
        <button onClick={() => fitToScreen()} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="نمایش کل گراف"><Maximize className="h-4 w-4" /></button>
        <button onClick={resetView} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="بازنشانی"><RotateCcw className="h-4 w-4" /></button>
      </div>

      <svg
        ref={svgRef}
        width={size.w}
        height={size.h}
        className="block touch-none cursor-grab active:cursor-grabbing"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerLeave={endDrag}
        onClick={() => { if (!dragRef.current && !movedRef.current) { onSelect?.(null); onSelectRule?.(null); } }}
      >
        <defs>
          <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
            <circle cx="1.5" cy="1.5" r="1" fill="#e2e8f0" />
          </pattern>
          <marker id="rule-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill="#c2410c" />
          </marker>
        </defs>
        <rect width={size.w} height={size.h} fill="url(#grid)" />

        <g transform={transform}>
          {/* یال‌های موجود (گراف دانش) */}
          {visibleEdges.map((e) => {
            const a = positions[e.source];
            const b = positions[e.target];
            if (!a || !b) return null;
            const style = STROKE_BY_TYPE[e.type];
            const color = style.color || nodeById[e.source]?.color || "#94a3b8";
            const active = isEdgeActive(e);
            const dim = hasFocus && !active;
            const op = edgeOpacity(e);
            const w = active && !ruleActive ? style.width + 1.6 : style.width;
            return (
              <g key={e.id}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="transparent" strokeWidth={8} pointerEvents="stroke" />
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={color} strokeWidth={w} strokeOpacity={op} strokeDasharray={style.dash || undefined} strokeLinecap="round" pointerEvents="none" />
              </g>
            );
          })}

          {/* نودهای موجود */}
          {nodes.map((n) => {
            const p = positions[n.id];
            if (!p) return null;
            const r = NODE_R[n.type];
            const active = isNodeActive(n.id);
            const sel = selectedId === n.id;
            const op = nodeOpacity(n);
            const showLabel = nodeShowLabel(n);
            const fontSize = n.type === "category" ? 11 : n.type === "class" ? 9.5 : n.type === "generic" ? 9 : 8.5;
            return (
              <g
                key={n.id}
                transform={`translate(${p.x} ${p.y})`}
                data-node="1"
                style={{ cursor: "pointer", opacity: op }}
                onPointerDown={(e) => onNodePointerDown(e, n.id)}
                onClick={(e) => { e.stopPropagation(); if (!movedRef.current) { onSelect?.(n.id); onSelectRule?.(null); } }}
                onMouseEnter={() => setHover(n.id)}
                onMouseLeave={() => setHover((h) => (h === n.id ? null : h))}
              >
                {sel && <circle r={r + 7} fill="none" stroke={n.color} strokeWidth={2.5} strokeOpacity={0.5} />}
                <circle r={r} fill={n.color} stroke="#ffffff" strokeWidth={n.type === "category" || n.type === "class" ? 3 : 2} />
                {showLabel && (
                  <text textAnchor="middle" y={r + (n.type === "category" ? 16 : 12)} fontSize={fontSize} fontWeight={n.type === "category" || n.type === "class" ? 600 : 500} fill="#334155" className="select-none pointer-events-none">
                    {n.label}
                  </text>
                )}
              </g>
            );
          })}

          {/* لایه overlay قوانین تداعی */}
          {ruleActive && (
            <RuleOverlay
              rules={filteredRules}
              rulePositions={rulePositions}
              productPositions={positions}
              highlightedRuleIds={highlightedRuleIds}
              selectedRuleId={selectedRuleId}
              hoveredRule={hoveredRule}
              zoom={zoom}
              onSelectRule={onSelectRule}
              onHoverRule={setHoveredRule}
            />
          )}
        </g>
      </svg>

      {/* تول‌تیپ نود */}
      {hoverInfo && hoverInfo.id !== selectedId && !hoveredRule && (
        <div className="pointer-events-none absolute z-30 max-w-[240px] rounded-xl border border-border bg-popover/95 px-3 py-2 text-xs shadow-pop backdrop-blur" style={{ left: clamp(hoverPos.x + 12, 8, size.w - 252), top: clamp(hoverPos.y + 12, 8, size.h - 120) }}>
          <p className="font-semibold text-foreground">{hoverInfo.type === "product" ? hoverInfo.brandName : hoverInfo.name}</p>
          <p className="mt-0.5 text-muted-foreground">
            {hoverInfo.type === "category" ? `دسته‌بندی • ${hoverInfo.classCount} کلاس` : hoverInfo.type === "class" ? `کلاس دارویی • ${hoverInfo.genericCount} ژنریک • ${hoverInfo.categoryCount} دسته` : hoverInfo.type === "generic" ? `ژنریک • ${hoverInfo.productCount} محصول` : "محصول تجاری"}
          </p>
        </div>
      )}

      {/* تول‌تیپ قانون */}
      {hoverRuleInfo && (
        <div className="pointer-events-none absolute z-30 max-w-[260px] rounded-xl border border-amber-300 bg-popover/95 px-3 py-2 text-xs shadow-pop backdrop-blur" style={{ left: clamp(hoverPos.x + 12, 8, size.w - 272), top: clamp(hoverPos.y + 12, 8, size.h - 160) }}>
          <p className="font-semibold text-foreground">قانون تداعی #{toFa(hoverRuleInfo.id)}</p>
          <p className="mt-1 text-muted-foreground"><span className="text-amber-600">پیش‌شرط:</span> {hoverRuleInfo.antecedents.map(productLabel).join("، ")}</p>
          <p className="text-muted-foreground"><span className="text-orange-600">پیشنهادی:</span> {hoverRuleInfo.consequents.map(productLabel).join("، ")}</p>
          <p className="mt-1 text-muted-foreground">اطمینان: {toFa(Number(ruleMetrics(hoverRuleInfo).confidencePct))}٪ • Lift: {toFa(Number(ruleMetrics(hoverRuleInfo).lift))} • پشتیبانی: {toFa(Number(ruleMetrics(hoverRuleInfo).supportPct))}٪</p>
        </div>
      )}
    </div>
  );
}