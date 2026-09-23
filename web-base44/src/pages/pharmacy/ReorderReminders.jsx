import React, { useState } from "react";
import { RotateCw, Filter } from "lucide-react";
import ReorderCard from "@/components/pharmacy/ReorderCard";
import { reorderReminders, toFa } from "@/data/demoData";

const filters = [
  { value: "all", label: "همه" },
  { value: "overdue", label: "دار تأخیر" },
  { value: "ontime", label: "به‌موقع" },
];

export default function ReorderReminders() {
  const [filter, setFilter] = useState("all");
  const list = reorderReminders.filter((r) =>
    filter === "all" ? true : filter === "overdue" ? r.overdue > 0 : r.overdue === 0
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <RotateCw className="h-6 w-6 text-primary" /> یادآوری سفارش مجدد
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {toFa(list.length)} قلم بر اساس الگوی خرید شما زمان سفارش مجددشان فرا رسیده است.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {filters.map((f) => (
          <button
            key={f.value}
            onClick={() => setFilter(f.value)}
            className={`rounded-xl px-3.5 py-2 text-sm font-medium transition ${
              filter === f.value ? "bg-primary text-primary-foreground shadow-soft" : "border border-border bg-card text-muted-foreground hover:bg-accent"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {list.map((r) => (
          <ReorderCard key={r.id} reminder={r} />
        ))}
      </div>
    </div>
  );
}