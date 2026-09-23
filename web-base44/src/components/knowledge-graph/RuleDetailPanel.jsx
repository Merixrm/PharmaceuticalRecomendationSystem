import React from "react";
import { X, ArrowLeftRight, Percent, TrendingUp, Layers, Boxes } from "lucide-react";
import { ruleMetrics, productLabel } from "@/data/associationRules";
import { toFa } from "@/data/demoData";

function Metric({ icon: Icon, label, value, color }) {
  return (
    <div className="flex items-center gap-2 rounded-xl bg-muted/40 px-3 py-2.5">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: `${color}1a`, color }}>
        <Icon className="h-4 w-4" />
      </span>
      <div className="leading-tight">
        <p className="text-[11px] text-muted-foreground">{label}</p>
        <p className="text-sm font-semibold text-foreground">{value}</p>
      </div>
    </div>
  );
}

export default function RuleDetailPanel({ rule, onClear, onSelectProduct }) {
  if (!rule) return null;
  const m = ruleMetrics(rule);

  return (
    <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg text-white" style={{ background: "#f59e0b" }}>
            <ArrowLeftRight className="h-4 w-4" />
          </span>
          <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] text-amber-600">قانون تداعی</span>
        </div>
        <button onClick={onClear} className="text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
      </div>

      <h3 className="mt-3 text-lg font-semibold text-foreground">قانون تداعی #{toFa(rule.id)}</h3>

      <div className="mt-4">
        <p className="mb-1.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <Layers className="h-3.5 w-3.5 text-amber-500" /> محصولات پیش‌شرط (Antecedents)
        </p>
        <div className="space-y-1.5">
          {rule.antecedents.map((id) => (
            <button
              key={id}
              onClick={() => onSelectProduct?.(id)}
              className="flex w-full items-center gap-2 rounded-lg bg-amber-50/60 px-3 py-2 text-right text-sm text-foreground transition hover:bg-amber-50"
            >
              <span className="h-2 w-2 rounded-full bg-amber-500" />
              {productLabel(id)}
              <span className="ms-auto text-[10px] text-muted-foreground">{id}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="my-3 flex justify-center text-amber-500">
        <ArrowLeftRight className="h-5 w-5 rotate-90" />
      </div>

      <div>
        <p className="mb-1.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <Boxes className="h-3.5 w-3.5 text-orange-500" /> محصولات پیشنهادی (Consequents)
        </p>
        <div className="space-y-1.5">
          {rule.consequents.map((id) => (
            <button
              key={id}
              onClick={() => onSelectProduct?.(id)}
              className="flex w-full items-center gap-2 rounded-lg bg-orange-50/60 px-3 py-2 text-right text-sm text-foreground transition hover:bg-orange-50"
            >
              <span className="h-2 w-2 rounded-full bg-orange-500" />
              {productLabel(id)}
              <span className="ms-auto text-[10px] text-muted-foreground">{id}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2">
        <Metric icon={Percent} label="اطمینان" value={`${toFa(Number(m.confidencePct))}٪`} color="#0d9488" />
        <Metric icon={TrendingUp} label="Lift" value={toFa(Number(m.lift))} color="#7c3aed" />
        <Metric icon={Layers} label="پشتیبانی" value={`${toFa(Number(m.supportPct))}٪`} color="#2563eb" />
      </div>

    </div>
  );
}