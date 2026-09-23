import React from "react";
import { RULE_NODE_COLOR, RULE_ANTCEDENT_COLOR, RULE_CONSEQUENT_COLOR } from "@/data/associationRules";
import { toFa } from "@/data/demoData";

const RULE_R = 10;

// Renders the Association Rule overlay layer: rule nodes + directed edges (Product -> Rule -> Product).
// Existing product nodes are NOT duplicated here; only edges reference existing product positions.
export default function RuleOverlay({
  rules,
  rulePositions,
  productPositions,
  highlightedRuleIds,
  selectedRuleId,
  hoveredRule,
  zoom,
  onSelectRule,
  onHoverRule,
}) {
  const hasFocus = highlightedRuleIds.size > 0;
  const showLabels = zoom >= 0.62;

  // Shorten an edge so its arrowhead lands on the border of the target node, not its center.
  const shorten = (ax, ay, bx, by, backOff) => {
    const dx = bx - ax, dy = by - ay;
    const len = Math.hypot(dx, dy) || 1;
    return { x: bx - (dx / len) * backOff, y: by - (dy / len) * backOff };
  };

  const edgeOpacity = (ruleId) => {
    if (hasFocus) return highlightedRuleIds.has(ruleId) ? 1 : 0.05;
    return 1;
  };
  const nodeOpacity = (ruleId) => {
    if (hasFocus) return highlightedRuleIds.has(ruleId) ? 1 : 0.22;
    return 0.92;
  };

  return (
    <g>
      {/* یال‌های قوانین */}
      {rules.map((r) => {
        const rp = rulePositions[r.id];
        if (!rp) return null;
        const op = edgeOpacity(r.id);
        const strong = highlightedRuleIds.has(r.id);
        const w = strong ? 2.2 : 1.4;
        const dim = hasFocus && !strong;
        return (
          <g key={`re-${r.id}`} opacity={op} style={{ pointerEvents: "none" }}>
            {r.antecedents.map((pid) => {
              const p = productPositions[pid];
              if (!p) return null;
              const end = shorten(p.x, p.y, rp.x, rp.y, RULE_R + 4);
              return (
                <line key={`a-${r.id}-${pid}`} x1={p.x} y1={p.y} x2={end.x} y2={end.y} stroke={RULE_ANTCEDENT_COLOR} strokeWidth={w} strokeLinecap="round" markerEnd="url(#rule-arrow)" />
              );
            })}
            {r.consequents.map((pid) => {
              const p = productPositions[pid];
              if (!p) return null;
              const end = shorten(rp.x, rp.y, p.x, p.y, 10);
              return (
                <line key={`c-${r.id}-${pid}`} x1={rp.x} y1={rp.y} x2={end.x} y2={end.y} stroke={RULE_CONSEQUENT_COLOR} strokeWidth={w} strokeDasharray={strong ? "6 3" : "5 4"} strokeLinecap="round" markerEnd="url(#rule-arrow)" />
              );
            })}
          </g>
        );
      })}

      {/* نودهای قوانین (لوزی متمایز) */}
      {rules.map((r) => {
        const rp = rulePositions[r.id];
        if (!rp) return null;
        const op = nodeOpacity(r.id);
        const sel = selectedRuleId === r.id;
        const hov = hoveredRule === r.id;
        const show = showLabels || sel || hov || (hasFocus && highlightedRuleIds.has(r.id));
        return (
          <g
            key={`rn-${r.id}`}
            transform={`translate(${rp.x} ${rp.y})`}
            style={{ cursor: "pointer" }}
            opacity={op}
            onPointerDown={(e) => { e.stopPropagation(); }}
            onClick={(e) => { e.stopPropagation(); onSelectRule?.(r.id); }}
            onMouseEnter={() => onHoverRule?.(r.id)}
            onMouseLeave={() => onHoverRule?.(null)}
          >
            {sel && <circle r={RULE_R + 6} fill="none" stroke={RULE_NODE_COLOR} strokeWidth={2.5} strokeOpacity={0.5} />}
            <polygon
              points={`0,${-RULE_R} ${RULE_R},0 0,${RULE_R} ${-RULE_R},0`}
              fill={RULE_NODE_COLOR}
              stroke="#ffffff"
              strokeWidth={2}
            />
            {show && (
              <text
                textAnchor="middle"
                y={RULE_R + 13}
                fontSize={9}
                fontWeight={600}
                fill="#92400e"
                className="pointer-events-none select-none"
              >
                {`قانون ${toFa(r.id)}`}
              </text>
            )}
          </g>
        );
      })}
    </g>
  );
}