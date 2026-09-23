import React from "react";
import { Minus, Plus } from "lucide-react";
import { cn } from "@/lib/utils";
import { toFa } from "@/data/demoData";

export default function QuantitySelector({ value, onChange, size = "md", min = 1, max = 999 }) {
  const sizes = { sm: "h-8 w-8", md: "h-9 w-9", lg: "h-10 w-10" };
  const icon = { sm: "h-3.5 w-3.5", md: "h-4 w-4", lg: "h-5 w-5" };
  return (
    <div className="flex items-center gap-1 rounded-xl border border-border bg-muted/40 p-1">
      <button
        onClick={() => onChange(Math.max(min, value - 1))}
        className={cn("flex items-center justify-center rounded-lg bg-card text-foreground shadow-sm transition hover:bg-accent", sizes[size])}
        aria-label="کاهش"
      >
        <Minus className={icon[size]} />
      </button>
      <span className="w-8 text-center text-sm font-bold tabular-nums">{toFa(value)}</span>
      <button
        onClick={() => onChange(Math.min(max, value + 1))}
        className={cn("flex items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm transition hover:opacity-90", sizes[size])}
        aria-label="افزایش"
      >
        <Plus className={icon[size]} />
      </button>
    </div>
  );
}