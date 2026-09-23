import React from "react";
import { X, Link2, Network, GitBranch, MousePointerClick } from "lucide-react";
import { toFa } from "@/data/demoData";
import { edgeById, nodeConnections, nodeLabel, graphStats, generics } from "@/data/genericGraphData";

const TYPE_LABEL = {
  CATEGORY_GENERIC: "عضویت دسته",
  GENERIC_GENERIC: "ارتباط خرید",
};
const TYPE_COLOR = {
  CATEGORY_GENERIC: "#94a3b8",
  GENERIC_GENERIC: "#14b8a6",
};
const STRENGTH_COLOR = { Strong: "#0d9488", Medium: "#14b8a6", Weak: "#94a3b8" };

export default function GraphSidePanel({ selectedNode, selectedEdge, onSelectNode, onSelectEdge, onClear }) {
  let content;

  if (selectedEdge) {
    const e = selectedEdge;
    const sLabel = nodeLabel(e.source);
    const tLabel = nodeLabel(e.target);
    const rows = [];
    if (e.type === "GENERIC_GENERIC") {
      rows.push(["قدرت ارتباط", e.strengthFa, STRENGTH_COLOR[e.strength]]);
      rows.push(["وزن", toFa(e.weight.toFixed(2))]);
      rows.push(["پشتیبانی (Support)", toFa(e.support.toFixed(3))]);
      rows.push(["اطمینان A→B", toFa(e.confidence.toFixed(3))]);
      rows.push(["اطمینان B→A", toFa(e.reverse_confidence.toFixed(3))]);
      rows.push(["Lift", toFa(e.lift.toFixed(2))]);
      rows.push(["پوشش داروخانه‌ای", toFa(e.pharmacy_coverage.toFixed(2))]);
      rows.push(["تعداد تعامل", toFa(e.interaction_count)]);
    }
    content = (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <span className="rounded-lg px-2.5 py-1 text-xs font-semibold text-white" style={{ background: TYPE_COLOR[e.type] }}>
            {TYPE_LABEL[e.type]}
          </span>
          <button onClick={onClear} className="text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
        </div>
        <div className="space-y-2 rounded-xl border border-border bg-muted/40 p-3">
          <div>
            <p className="text-[11px] text-muted-foreground">مبدأ — {sLabel?.kind === "category" ? "دسته" : "ژنریک"}</p>
            <p className="text-sm font-semibold text-foreground">{sLabel?.name}</p>
          </div>
          <div className="flex justify-center text-muted-foreground"><Link2 className="h-4 w-4" /></div>
          <div>
            <p className="text-[11px] text-muted-foreground">مقصد — {tLabel?.kind === "category" ? "دسته" : "ژنریک"}</p>
            <p className="text-sm font-semibold text-foreground">{tLabel?.name}</p>
          </div>
        </div>
        {rows.length > 0 && (
          <div className="space-y-2">
            {rows.map(([label, val, color]) => (
              <div key={label} className="flex items-center justify-between rounded-lg bg-card px-3 py-2 text-xs">
                <span className="text-muted-foreground">{label}</span>
                <span className="font-semibold" style={color ? { color } : { color: "hsl(var(--foreground))" }}>{val}</span>
              </div>
            ))}
          </div>
        )}
        {e.type === "CATEGORY_GENERIC" && (
          <p className="text-[11px] leading-6 text-muted-foreground">
            این یال نمایانگر عضویت ساختاری ژنریک در دسته‌بندی است و امتیاز ارتباطی ندارد (وزن = ۱٫۰).
          </p>
        )}
        {e.type === "GENERIC_GENERIC" && (
          <p className="text-[11px] leading-6 text-muted-foreground">
            این ارتباط از هم‌خرودی ژنریک‌ها در سابقه خرید مشتق شده است.
            {e.sameCategory ? " هر دو ژنریک در یک دسته‌بندی هستند." : " این دو ژنریک در دسته‌های متفاوتی قرار دارند."}
          </p>
        )}
      </div>
    );
  } else if (selectedNode) {
    const info = nodeLabel(selectedNode.id);
    if (info.kind === "category") {
      const gens = generics.filter((g) => g.categoryId === selectedNode.id);
      content = (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="rounded-lg px-2.5 py-1 text-xs font-semibold text-white" style={{ background: info.color }}>
              دسته‌بندی دارویی
            </span>
            <button onClick={onClear} className="text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
          </div>
          <div className="rounded-xl border border-border bg-muted/40 p-3">
            <p className="text-base font-semibold text-foreground">{info.name}</p>
            <p className="text-[11px] text-muted-foreground">نام انگلیسی: {info.nameEn}</p>
            <p className="mt-1 text-xs text-primary">تعداد ژنریک‌ها: {toFa(info.count)}</p>
          </div>
          <div>
            <p className="mb-2 text-xs font-semibold text-foreground">ژنریک‌های این دسته ({toFa(gens.length)})</p>
            <div className="space-y-1.5">
              {gens.map((g) => (
                <button
                  key={g.id}
                  onClick={() => onSelectNode("generic", g.id)}
                  className="flex w-full items-center gap-2 rounded-lg border border-border bg-card px-2.5 py-2 text-right text-xs transition hover:bg-accent"
                >
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: info.color }} />
                  <span className="min-w-0 flex-1 truncate text-foreground">{g.nameFa}</span>
                  <span className="shrink-0 text-muted-foreground">{g.nameEn}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      );
    } else {
      const conns = [...(nodeConnections[selectedNode.id] || new Set())]
        .map((eid) => edgeById[eid])
        .sort((a, b) => b.weight - a.weight)
        .slice(0, 12);
      content = (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="rounded-lg px-2.5 py-1 text-xs font-semibold text-white" style={{ background: info.color }}>
              داروی ژنریک
            </span>
            <button onClick={onClear} className="text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
          </div>
          <div className="rounded-xl border border-border bg-muted/40 p-3">
            <p className="text-base font-semibold text-foreground">{info.name}</p>
            <p className="text-[11px] text-muted-foreground">نام انگلیسی: {info.nameEn}</p>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-muted-foreground">
              <span className="h-2 w-2 rounded-full" style={{ background: info.color }} />
              دسته: {info.category}
            </p>
          </div>
          <div>
            <p className="mb-2 text-xs font-semibold text-foreground">ارتباطات مستقیم ({toFa(conns.length)})</p>
            <div className="space-y-1.5">
              {conns.map((e) => {
                const other = e.source === selectedNode.id ? e.target : e.source;
                const ol = nodeLabel(other);
                return (
                  <button
                    key={e.id}
                    onClick={() => onSelectEdge(e.id)}
                    className="flex w-full items-center gap-2 rounded-lg border border-border bg-card px-2.5 py-2 text-right text-xs transition hover:bg-accent"
                  >
                    <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: TYPE_COLOR[e.type] }} />
                    <span className="min-w-0 flex-1 truncate text-foreground">{ol?.name}</span>
                    <span className="shrink-0 text-muted-foreground">{e.type === "CATEGORY_GENERIC" ? "عضویت" : toFa(e.weight.toFixed(2))}</span>
                  </button>
                );
              })}
              {conns.length === 0 && <p className="text-[11px] text-muted-foreground">ارتباطی یافت نشد.</p>}
            </div>
          </div>
        </div>
      );
    }
  } else {
    content = (
      <div className="space-y-4">
        <div className="flex items-center gap-2 text-primary">
          <MousePointerClick className="h-4 w-4" />
          <h3 className="text-sm font-semibold text-foreground">راهنمای گراف</h3>
        </div>
        <p className="text-[11px] leading-6 text-muted-foreground">
          هر خوشه یک دسته‌بندی دارویی است؛ نود بزرگ = دسته و نودهای کوچک = ژنریک‌های زیرمجموعه. یال‌های نازک بین خوشه‌ها، ارتباطات مبتنی بر هم‌خرودی در سابقه خرید را نشان می‌دهند. روی نود یا یال کلیک کنید.
        </p>
        <div className="space-y-2">
          {[
            { icon: GitBranch, color: TYPE_COLOR.CATEGORY_GENERIC, label: TYPE_LABEL.CATEGORY_GENERIC, count: graphStats.structuralEdges },
            { icon: Link2, color: TYPE_COLOR.GENERIC_GENERIC, label: TYPE_LABEL.GENERIC_GENERIC, count: graphStats.coOccurrenceEdges },
          ].map((r) => {
            const Icon = r.icon;
            return (
              <div key={r.label} className="flex items-center gap-2.5 rounded-lg border border-border bg-card px-3 py-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-md" style={{ background: `${r.color}1a`, color: r.color }}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="flex-1 text-xs text-foreground">{r.label}</span>
                <span className="text-xs font-semibold text-primary">{toFa(r.count)}</span>
              </div>
            );
          })}
        </div>
        <div className="rounded-xl border border-border bg-muted/40 p-3">
          <p className="mb-2 text-[11px] font-semibold text-foreground">توزیع قدرت ارتباط‌ها</p>
          {[
            { label: "قوی", color: STRENGTH_COLOR.Strong, n: graphStats.strongCount },
            { label: "متوسط", color: STRENGTH_COLOR.Medium, n: graphStats.mediumCount },
            { label: "ضعیف", color: STRENGTH_COLOR.Weak, n: graphStats.weakCount },
          ].map((s) => {
            const total = Math.max(1, graphStats.strongCount + graphStats.mediumCount + graphStats.weakCount);
            return (
              <div key={s.label} className="mb-1.5 flex items-center gap-2">
                <span className="w-12 text-[11px] text-muted-foreground">{s.label}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-card">
                  <div className="h-full rounded-full" style={{ width: `${(s.n / total) * 100}%`, background: s.color }} />
                </div>
                <span className="w-6 text-left text-[11px] font-semibold text-foreground">{toFa(s.n)}</span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <aside className="w-full shrink-0 lg:w-80">
      <div className="rounded-2xl border border-border bg-card p-4 shadow-soft lg:max-h-[760px] lg:overflow-y-auto">
        {content}
      </div>
    </aside>
  );
}