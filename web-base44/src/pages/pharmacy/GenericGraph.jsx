import React from "react";
import { Network, GitBranch, Link2 } from "lucide-react";
import GenericNetworkGraph from "@/components/pharmacy/GenericNetworkGraph";
import { graphStats } from "@/data/genericGraphData";
import { toFa } from "@/data/demoData";

const stats = [
  { icon: Network, label: "دسته‌بندی‌ها", value: graphStats.categoryCount, color: "#59c8ff" },
  { icon: GitBranch, label: "ژنریک‌ها", value: graphStats.genericCount, color: "#88c088" },
  { icon: Link2, label: "یال‌های ارتباط", value: graphStats.coOccurrenceEdges, color: "#f5d76e" },
];

export default function GenericGraph() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-foreground">گراف دانش دارویی</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          خوشه‌های دسته‌بندی دارویی و ارتباطات ژنریک‌ها بر اساس سابقه خرید.
        </p>
      </div>

      <div className="grid grid-cols-3 gap-3">
        {stats.map((s) => {
          const Icon = s.icon;
          return (
            <div key={s.label} className="rounded-2xl border border-border bg-card p-3 shadow-soft">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: `${s.color}1a`, color: s.color }}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="text-xs text-muted-foreground">{s.label}</span>
              </div>
              <p className="mt-2 text-lg font-bold text-foreground">{toFa(s.value)}</p>
            </div>
          );
        })}
      </div>

      <GenericNetworkGraph />
    </div>
  );
}