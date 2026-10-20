import React from "react";
import { Tags } from "lucide-react";
import { toFa } from "@/lib/format";

// Product category filter. options: [{ name, count }]; "" selects every category.
export default function CategorySelect({ value, onChange, options }) {
  return (
    <label className="flex items-center gap-2 text-sm">
      <Tags className="h-4 w-4 shrink-0 text-muted-foreground" />
      <span className="shrink-0 text-muted-foreground">دسته‌بندی:</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-w-0 flex-1 rounded-xl border border-input bg-card px-3 py-2 text-sm outline-none focus:border-primary sm:flex-none"
      >
        <option value="">همه دسته‌ها</option>
        {options.map((o) => (
          <option key={o.name} value={o.name}>
            {o.name} ({toFa(o.count)})
          </option>
        ))}
      </select>
    </label>
  );
}

// Categories of a list of recommendation items with their counts, largest first, "سایر" last.
export function categoryOptions(items) {
  const counts = {};
  for (const item of items) {
    const name = item.product?.category || "سایر";
    counts[name] = (counts[name] || 0) + 1;
  }
  return Object.entries(counts)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => (a.name === "سایر") - (b.name === "سایر") || b.count - a.count);
}
