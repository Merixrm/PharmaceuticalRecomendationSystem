import React, { useState, useMemo } from "react";
import { Search, X, Network, Pill, Box, Link2, FlaskConical, ArrowLeftRight, SlidersHorizontal } from "lucide-react";
import GraphCanvas from "@/components/knowledge-graph/GraphCanvas";
import NodeDetailPanel from "@/components/knowledge-graph/NodeDetailPanel";
import RuleDetailPanel from "@/components/knowledge-graph/RuleDetailPanel";
import { stats, RELATIONSHIP_TYPES } from "@/data/pharmaGraphData";
import { associationRules, filterRules } from "@/data/associationRules";
import { toFa } from "@/data/demoData";
import { cn } from "@/lib/utils";

const TYPE_LABELS = {
  category_class: "دسته ← کلاس",
  class_generic: "کلاس ← ژنریک",
  generic_product: "ژنریک ← محصول",
  same_active_ingredient: "ماده مؤثره مشترک",
  different_dosage_form: "فرم دارویی متفاوت",
};
const TYPE_COLOR = {
  category_class: "#0d9488",
  class_generic: "#7c3aed",
  generic_product: "#2563eb",
  same_active_ingredient: "#94a3b8",
  different_dosage_form: "#f59e0b",
};

const MODES = [
  { value: "structure", label: "ساختار دارویی" },
  { value: "rules", label: "روابط توصیه‌ای" },
];

const DEFAULT_FILTERS = { minConfidence: 0, minLift: 0, minSupport: 0, minSize: 1, maxSize: 99 };

const statItems = [
  { icon: Network, label: "دسته‌بندی‌ها", value: stats.categoryCount, color: "#0d9488" },
  { icon: FlaskConical, label: "کلاس‌های دارویی", value: stats.classCount, color: "#7c3aed" },
  { icon: Pill, label: "داروهای ژنریک", value: stats.genericCount, color: "#2563eb" },
  { icon: Box, label: "محصولات تجاری", value: stats.productCount, color: "#64748b" },
  { icon: Link2, label: "روابط ساختاری", value: stats.relationshipCount, color: "#f59e0b" },
  { icon: ArrowLeftRight, label: "قوانین تداعی", value: associationRules.length, color: "#ea580c" },
];

function FilterSlider({ label, value, min, max, step, onChange, format }) {
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-[11px]">
        <span className="text-muted-foreground">{label}</span>
        <span className="font-semibold text-foreground">{format ? format(value) : toFa(value)}</span>
      </div>
      <input
        type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-muted accent-amber-500"
      />
    </div>
  );
}

export default function KnowledgeGraph() {
  const [search, setSearch] = useState("");
  const [hidden, setHidden] = useState(new Set());
  const [selectedId, setSelectedId] = useState(null);
  const [selectedRuleId, setSelectedRuleId] = useState(null);
  const [mode, setMode] = useState("structure");
  const [ruleFilters, setRuleFilters] = useState(DEFAULT_FILTERS);
  const [showFilters, setShowFilters] = useState(false);

  const toggleType = (t) =>
    setHidden((prev) => {
      const next = new Set(prev);
      next.has(t) ? next.delete(t) : next.add(t);
      return next;
    });

  const ruleActive = mode === "rules" || mode === "both";
  const visibleRuleCount = useMemo(() => filterRules(associationRules, ruleFilters).length, [ruleFilters]);
  const selectedRule = useMemo(() => associationRules.find((r) => r.id === selectedRuleId) || null, [selectedRuleId]);

  const setFilter = (key, val) => setRuleFilters((f) => ({ ...f, [key]: val }));

  const handleSelectNode = (id) => {
    setSelectedId(id);
    if (id) setSelectedRuleId(null);
  };
  const handleSelectRule = (id) => {
    setSelectedRuleId(id);
    if (id) setSelectedId(null);
  };

  return (
    <div className="flex flex-col bg-muted/20 lg:h-[calc(100vh-7rem)]">
      {/* هدر */}
      <header className="border-b border-border bg-card/80 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary text-primary-foreground">
              <Network className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-semibold text-foreground">گراف دانش دارویی</h1>
              <p className="text-[11px] text-muted-foreground">Pharmaceutical Knowledge Graph</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5">
            {statItems.map((s) => (
              <div key={s.label} className="flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg" style={{ background: `${s.color}1a`, color: s.color }}>
                  <s.icon className="h-4 w-4" />
                </span>
                <div className="leading-tight">
                  <p className="text-sm font-semibold text-foreground">{toFa(s.value)}</p>
                  <p className="text-[10px] text-muted-foreground">{s.label}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* نوار کنترل */}
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-3 px-4 pb-3 sm:px-6">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="جستجوی دسته، کلاس، ژنریک یا محصول..."
              className="w-full rounded-xl border border-input bg-background py-2.5 ps-4 pe-10 text-sm outline-none focus:border-primary"
            />
            {search && (
              <button onClick={() => setSearch("")} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {/* انتخاب حالت نمایش */}
          <div className="flex items-center gap-1 rounded-xl border border-border bg-muted/40 p-1">
            {MODES.map((m) => (
              <button
                key={m.value}
                onClick={() => setMode(m.value)}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-[12px] font-medium transition",
                  mode === m.value ? "bg-primary text-primary-foreground shadow-soft" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {m.label}
              </button>
            ))}
          </div>

          {/* فیلتر قوانین */}
          {ruleActive && (
            <button
              onClick={() => setShowFilters((v) => !v)}
              className={cn(
                "flex items-center gap-1.5 rounded-xl border px-3 py-2 text-[12px] transition",
                showFilters ? "border-amber-400 bg-amber-50 text-amber-700" : "border-border bg-card text-muted-foreground hover:bg-accent"
              )}
            >
              <SlidersHorizontal className="h-4 w-4" />
              فیلتر قوانین
              <span className="rounded-full bg-amber-100 px-1.5 text-[10px] font-bold text-amber-700">{toFa(visibleRuleCount)}</span>
            </button>
          )}
        </div>

        {/* فیلتر روابط ساختاری */}
        {!ruleActive && (
          <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-1.5 px-4 pb-3 sm:px-6">
            <span className="text-[11px] text-muted-foreground">نمایش روابط:</span>
            {RELATIONSHIP_TYPES.map((t) => {
              const on = !hidden.has(t);
              return (
                <button
                  key={t}
                  onClick={() => toggleType(t)}
                  className={cn("flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 text-[11px] transition", on ? "border-transparent text-white" : "border-border bg-muted/40 text-muted-foreground")}
                  style={on ? { background: TYPE_COLOR[t] } : {}}
                >
                  <span className="h-2 w-2 rounded-full" style={{ background: on ? "#fff" : TYPE_COLOR[t] }} />
                  {TYPE_LABELS[t]}
                </button>
              );
            })}
          </div>
        )}

        {/* پنل فیلتر قوانین تداعی */}
        {ruleActive && showFilters && (
          <div className="mx-auto max-w-[1400px] px-4 pb-3 sm:px-6">
            <div className="grid gap-4 rounded-2xl border border-amber-200 bg-amber-50/40 p-4 sm:grid-cols-2 lg:grid-cols-4">
              <FilterSlider label="حداقل اطمینان" value={ruleFilters.minConfidence} min={0} max={1} step={0.05} onChange={(v) => setFilter("minConfidence", v)} format={(v) => `${toFa(Math.round(v * 100))}٪`} />
              <FilterSlider label="حداقل Lift" value={ruleFilters.minLift} min={0} max={2500} step={1} onChange={(v) => setFilter("minLift", v)} />
              <FilterSlider label="حداقل پشتیبانی (٪)" value={ruleFilters.minSupport} min={0} max={0.005} step={0.0001} onChange={(v) => setFilter("minSupport", v)} format={(v) => `${toFa(Math.round(v * 10000) / 100)}٪`} />
              <FilterSlider label="حداقل تعداد پیش‌شرط" value={ruleFilters.minSize} min={1} max={4} step={1} onChange={(v) => setFilter("minSize", v)} />
              <div className="flex items-end justify-end sm:col-span-2 lg:col-span-1">
                <button onClick={() => setRuleFilters(DEFAULT_FILTERS)} className="rounded-lg border border-border bg-card px-3 py-1.5 text-[11px] text-muted-foreground hover:bg-accent">بازنشانی فیلترها</button>
              </div>
            </div>
          </div>
        )}
      </header>

      {/* بدنه */}
      <main className="flex min-h-0 flex-1 flex-col gap-4 p-4 sm:p-6 lg:flex-row">
        <GraphCanvas
          searchQuery={search}
          hiddenTypes={Array.from(hidden)}
          selectedId={selectedId}
          onSelect={handleSelectNode}
          mode={mode}
          ruleFilters={ruleFilters}
          selectedRuleId={selectedRuleId}
          onSelectRule={handleSelectRule}
        />
        <aside className="w-full shrink-0 lg:w-80 lg:overflow-y-auto">
          {selectedRule ? (
            <RuleDetailPanel rule={selectedRule} onClear={() => setSelectedRuleId(null)} onSelectProduct={handleSelectNode} />
          ) : (
            <NodeDetailPanel selectedId={selectedId} onClear={() => setSelectedId(null)} onSelectNode={handleSelectNode} />
          )}
        </aside>
      </main>
    </div>
  );
}