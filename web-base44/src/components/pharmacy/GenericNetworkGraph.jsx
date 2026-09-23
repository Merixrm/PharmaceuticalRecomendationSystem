import React, { useMemo, useRef, useState, useEffect, useCallback } from "react";
import { ZoomIn, ZoomOut, Maximize, RotateCcw, Search, X } from "lucide-react";
import { toFa } from "@/data/demoData";
import {
  categories, generics, edges, edgeById, nodeConnections, nodeLabel,
} from "@/data/genericGraphData";
import GraphSidePanel from "@/components/pharmacy/GraphSidePanel";

const CATEGORY_R = 26;
const GENERIC_R = 7;
const BG = "#2c3238";

function clamp(v, min, max) {
  return Math.max(min, Math.min(max, v));
}

// --- Layout: categories around a big circle; generics in a small ring around their category ---
function buildLayout() {
  const pos = {};
  const R = 380;
  const n = categories.length;
  categories.forEach((c, i) => {
    const theta = (i / n) * Math.PI * 2 - Math.PI / 2;
    const cx = Math.cos(theta) * R;
    const cy = Math.sin(theta) * R;
    pos[c.id] = { x: cx, y: cy };
    const gens = generics.filter((g) => g.categoryId === c.id);
    const m = gens.length;
    const r2 = 82;
    gens.forEach((g, k) => {
      const a = (k / m) * Math.PI * 2 + (i * 0.3);
      pos[g.id] = { x: cx + Math.cos(a) * r2, y: cy + Math.sin(a) * r2 };
    });
  });
  return pos;
}

function catColor(id) {
  return categories.find((c) => c.id === id)?.color || "#94a3b8";
}

// --- Edge visual style ---
function edgeStyle(e, active, hasSelection) {
  if (e.type === "CATEGORY_GENERIC") {
    const col = catColor(e.source);
    return {
      width: active ? 2.2 : 1.1,
      color: active ? col : col,
      opacity: active ? 0.9 : hasSelection ? 0.05 : 0.28,
    };
  }
  // co-occurrence
  return {
    width: active ? 1 + e.weight * 3.5 : 0.35 + e.weight * 1.8,
    color: active ? "#ffffff" : "#cbd5e1",
    opacity: active ? 0.85 : hasSelection ? 0.04 : 0.05 + e.weight * 0.16,
  };
}

function matchSearch(id, q) {
  const q2 = q.toLowerCase();
  const c = categories.find((x) => x.id === id);
  if (c) return c.nameFa.includes(q) || c.nameEn.toLowerCase().includes(q2) || c.id.includes(q2);
  const g = generics.find((x) => x.id === id);
  if (g) return g.nameFa.includes(q) || g.nameEn.toLowerCase().includes(q2) || g.id.includes(q2);
  return false;
}

function genericCountForCategory(cid) {
  return generics.filter((g) => g.categoryId === cid).length;
}

export default function GenericNetworkGraph() {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const [size, setSize] = useState({ w: 900, h: 620 });
  const [positions, setPositions] = useState(() => buildLayout());
  const [zoom, setZoom] = useState(0.62);
  const [pan, setPan] = useState({ x: 450, y: 310 });
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [hover, setHover] = useState(null);
  const [hoverPos, setHoverPos] = useState({ x: 0, y: 0 });
  const [search, setSearch] = useState("");
  const dragRef = useRef(null);
  const movedRef = useRef(false);
  const didFit = useRef(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const update = () => {
      const r = el.getBoundingClientRect();
      setSize({ w: r.width, h: 620 });
      if (!didFit.current && r.width > 0) {
        didFit.current = true;
        fitToScreen({ w: r.width, h: 620 });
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

  const { activeNodes, activeEdges } = useMemo(() => {
    const aN = new Set();
    const aE = new Set();
    if (selectedNode) {
      aN.add(selectedNode.id);
      (nodeConnections[selectedNode.id] || new Set()).forEach((eid) => {
        aE.add(eid);
        const e = edgeById[eid];
        if (e) { aN.add(e.source); aN.add(e.target); }
      });
    } else if (selectedEdge) {
      aE.add(selectedEdge.id);
      aN.add(selectedEdge.source);
      aN.add(selectedEdge.target);
    }
    return { activeNodes: aN, activeEdges: aE };
  }, [selectedNode, selectedEdge]);

  const hasSelection = !!(selectedNode || selectedEdge);
  const q = search.trim();

  const nodeActive = useCallback((id) => {
    if (hasSelection) return activeNodes.has(id);
    if (q) return matchSearch(id, q);
    return true;
  }, [hasSelection, activeNodes, q]);

  const onPointerDown = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    if (e.target.dataset && e.target.dataset.node) return;
    movedRef.current = false;
    dragRef.current = { mode: "pan", startScreen: { x: sx, y: sy }, startPan: { ...pan } };
    svgRef.current.setPointerCapture(e.pointerId);
  };

  const onNodePointerDown = (e, id) => {
    e.stopPropagation();
    const rect = svgRef.current.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    movedRef.current = false;
    dragRef.current = { mode: "node", nodeId: id, startScreen: { x: sx, y: sy }, startPos: { ...positions[id] } };
    svgRef.current.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e) => {
    const rect = svgRef.current.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    setHoverPos({ x: sx, y: sy });
    const d = dragRef.current;
    if (!d) return;
    if (Math.abs(sx - d.startScreen.x) > 3 || Math.abs(sy - d.startScreen.y) > 3) movedRef.current = true;
    if (d.mode === "pan") {
      setPan({ x: d.startPan.x + (sx - d.startScreen.x), y: d.startPan.y + (sy - d.startScreen.y) });
    } else if (d.mode === "node") {
      const dx = (sx - d.startScreen.x) / zoom;
      const dy = (sy - d.startScreen.y) / zoom;
      setPositions((prev) => ({ ...prev, [d.nodeId]: { x: d.startPos.x + dx, y: d.startPos.y + dy } }));
    }
  };

  const endDrag = (e) => {
    dragRef.current = null;
    if (svgRef.current && e?.pointerId != null) {
      try { svgRef.current.releasePointerCapture(e.pointerId); } catch (_) {}
    }
  };

  const selectNode = (type, id) => {
    setSelectedEdge(null);
    setSelectedNode((prev) => (prev && prev.type === type && prev.id === id ? null : { type, id }));
  };
  const selectEdge = (eid) => {
    setSelectedNode(null);
    setSelectedEdge((prev) => (prev && prev.id === eid ? null : edgeById[eid]));
  };
  const clearSelection = () => { setSelectedNode(null); setSelectedEdge(null); };

  const fitToScreen = (sz = size) => {
    const xs = Object.values(positions).map((p) => p.x);
    const ys = Object.values(positions).map((p) => p.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs);
    const minY = Math.min(...ys), maxY = Math.max(...ys);
    const bw = maxX - minX + 160;
    const bh = maxY - minY + 160;
    const z = clamp(Math.min(sz.w / bw, sz.h / bh), 0.3, 1.2);
    setZoom(z);
    setPan({ x: sz.w / 2 - ((minX + maxX) / 2) * z, y: sz.h / 2 - ((minY + maxY) / 2) * z });
  };

  const resetView = () => {
    clearSelection();
    setSearch("");
    setPositions(buildLayout());
    fitToScreen();
  };

  const zoomBy = (factor) => {
    const cx = size.w / 2, cy = size.h / 2;
    const nz = clamp(zoom * factor, 0.3, 3);
    setPan({ x: cx - (cx - pan.x) * (nz / zoom), y: cy - (cy - pan.y) * (nz / zoom) });
    setZoom(nz);
  };

  const tooltipNode = useMemo(() => (hover ? nodeLabel(hover) : null), [hover]);
  const transform = `translate(${pan.x} ${pan.y}) scale(${zoom})`;

  return (
    <div className="flex flex-col gap-4 lg:flex-row">
      {/* پنل کناری */}
      <GraphSidePanel
        selectedNode={selectedNode}
        selectedEdge={selectedEdge}
        onSelectNode={selectNode}
        onSelectEdge={selectEdge}
        onClear={clearSelection}
      />

      {/* ستون گراف */}
      <div ref={containerRef} className="relative min-w-0 flex-1">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="جستجوی دسته یا ژنریک..."
              className="w-full rounded-xl border border-input bg-background py-2.5 ps-4 pe-10 text-sm outline-none focus:border-primary"
            />
            {search && (
              <button onClick={() => setSearch("")} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
          <div className="flex items-center gap-1.5 rounded-xl border border-border bg-card p-1">
            <button onClick={() => zoomBy(1.2)} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="بزرگ‌نمایی"><ZoomIn className="h-4 w-4" /></button>
            <button onClick={() => zoomBy(1 / 1.2)} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="کوچک‌نمایی"><ZoomOut className="h-4 w-4" /></button>
            <button onClick={() => fitToScreen()} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="نمایش کل گراف"><Maximize className="h-4 w-4" /></button>
            <button onClick={resetView} className="flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-accent" title="بازنشانی"><RotateCcw className="h-4 w-4" /></button>
          </div>
        </div>

        <div className="relative overflow-hidden rounded-2xl border border-border shadow-soft" style={{ background: BG }}>
          <div className="absolute inset-0" style={{ backgroundImage: "radial-gradient(circle, #3a4046 1px, transparent 1px)", backgroundSize: "28px 28px" }} />
          <div className="absolute right-4 top-4 z-10 flex items-center gap-4 rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-xs text-slate-200 backdrop-blur">
            <div className="flex items-center gap-2">
              <span className="block h-4 w-4 rounded-full" style={{ background: "#59c8ff" }} />
              <span>دسته‌بندی</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="block h-2.5 w-2.5 rounded-full" style={{ background: "#cbd5e1" }} />
              <span>ژنریک</span>
            </div>
          </div>

          <svg
            ref={svgRef}
            width={size.w}
            height={size.h}
            className="relative z-[1] block cursor-grab active:cursor-grabbing touch-none"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={endDrag}
            onPointerLeave={endDrag}
            onClick={() => { if (!dragRef.current && !movedRef.current) clearSelection(); }}
          >
            <g transform={transform}>
              {/* یال‌ها */}
              {edges.map((e) => {
                const a = positions[e.source];
                const b = positions[e.target];
                if (!a || !b) return null;
                const active = activeEdges.has(e.id);
                const s = edgeStyle(e, active, hasSelection);
                const isStruct = e.type === "CATEGORY_GENERIC";
                return (
                  <g
                    key={e.id}
                    onClick={(ev) => { ev.stopPropagation(); selectEdge(e.id); }}
                    onPointerDown={(ev) => { ev.stopPropagation(); }}
                    style={{ cursor: "pointer" }}
                  >
                    <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="transparent" strokeWidth={isStruct ? 6 : 10} pointerEvents="stroke" />
                    <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={s.color} strokeWidth={s.width} opacity={s.opacity} strokeLinecap="round" pointerEvents="none" />
                  </g>
                );
              })}

              {/* نود ژنریک‌ها */}
              {generics.map((g) => {
                const pos = positions[g.id];
                if (!pos) return null;
                const active = nodeActive(g.id);
                const sel = selectedNode && selectedNode.type === "generic" && selectedNode.id === g.id;
                const col = catColor(g.categoryId);
                return (
                  <g
                    key={g.id}
                    transform={`translate(${pos.x} ${pos.y})`}
                    data-node="1"
                    style={{ cursor: "pointer" }}
                    onPointerDown={(e) => onNodePointerDown(e, g.id)}
                    onClick={(e) => { e.stopPropagation(); if (!movedRef.current) selectNode("generic", g.id); }}
                    onMouseEnter={() => setHover(g.id)}
                    onMouseLeave={() => setHover((h) => (h === g.id ? null : h))}
                    opacity={active ? 1 : 0.12}
                  >
                    <circle r={GENERIC_R} fill={col} stroke={sel ? "#ffffff" : "rgba(0,0,0,0.25)"} strokeWidth={sel ? 2.5 : 1} />
                    {active && (sel || hover === g.id) && (
                      <text textAnchor="middle" y={GENERIC_R + 12} fontSize={9} fill="#e5e7eb" className="select-none">{g.nameFa}</text>
                    )}
                  </g>
                );
              })}

              {/* نود دسته‌ها */}
              {categories.map((c) => {
                const pos = positions[c.id];
                if (!pos) return null;
                const active = nodeActive(c.id);
                const sel = selectedNode && selectedNode.type === "category" && selectedNode.id === c.id;
                const count = genericCountForCategory(c.id);
                return (
                  <g
                    key={c.id}
                    transform={`translate(${pos.x} ${pos.y})`}
                    data-node="1"
                    style={{ cursor: "pointer" }}
                    onPointerDown={(e) => onNodePointerDown(e, c.id)}
                    onClick={(e) => { e.stopPropagation(); if (!movedRef.current) selectNode("category", c.id); }}
                    onMouseEnter={() => setHover(c.id)}
                    onMouseLeave={() => setHover((h) => (h === c.id ? null : h))}
                    opacity={active ? 1 : 0.18}
                  >
                    {sel && <circle r={CATEGORY_R + 9} fill="none" stroke="#ffffff" strokeWidth={2} opacity={0.5} />}
                    <circle r={CATEGORY_R} fill={c.color} stroke="rgba(0,0,0,0.2)" strokeWidth={2} />
                    <text textAnchor="middle" y={5} fontSize={13} fontWeight={700} fill="#1f2937" className="select-none">{toFa(count)}</text>
                    <text textAnchor="middle" y={CATEGORY_R + 18} fontSize={12} fontWeight={600} fill="#e5e7eb" className="select-none">{c.nameFa}</text>
                  </g>
                );
              })}
            </g>
          </svg>

          {tooltipNode && !hasSelection && (
            <div
              className="pointer-events-none absolute z-20 w-56 rounded-xl border border-white/10 bg-black/70 p-3 text-xs text-slate-100 shadow-pop backdrop-blur"
              style={{ left: clamp(hoverPos.x + 14, 8, size.w - 230), top: clamp(hoverPos.y + 14, 8, size.h - 120) }}
            >
              {tooltipNode.kind === "category" ? (
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <span className="block h-3 w-3 rounded-full" style={{ background: tooltipNode.color }} />
                    <span className="font-semibold">{tooltipNode.name}</span>
                  </div>
                  <p className="text-slate-300">تعداد ژنریک‌ها: {toFa(tooltipNode.count)}</p>
                </div>
              ) : (
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <span className="block h-3 w-3 rounded-full" style={{ background: tooltipNode.color }} />
                    <span className="font-semibold">{tooltipNode.name}</span>
                  </div>
                  <p className="text-slate-300">دسته: {tooltipNode.category}</p>
                </div>
              )}
            </div>
          )}
        </div>

        <p className="mt-2 text-center text-xs text-muted-foreground">
          برای جابه‌جایی بکشید • زوم با چرخ ماوس • نودها قابل درگ هستند • روی نود یا یال کلیک کنید
        </p>
      </div>
    </div>
  );
}