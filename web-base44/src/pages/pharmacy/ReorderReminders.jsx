import React, { useState } from "react";
import { RotateCw } from "lucide-react";
import ReorderCard from "@/components/pharmacy/ReorderCard";
import ApiState from "@/components/ApiState";
import Pager from "@/components/Pager";
import CategorySelect, { categoryOptions } from "@/components/CategorySelect";
import { useReorders } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { toFa } from "@/lib/format";
import { useImpressions } from "@/lib/feedback";

const filters = [
  { value: "all", label: "همه" },
  { value: "overdue", label: "دارای تأخیر" },
  { value: "ontime", label: "به‌موقع" },
];

// Products per page (a full 3 x 3 grid).
const PAGE_SIZE = 9;

export default function ReorderReminders() {
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(0);
  const [category, setCategory] = useState("");
  const { pharmacyId } = usePharmacyId();
  const reorders = useReorders(pharmacyId);
  const byTiming = (reorders.data?.items ?? []).filter((r) =>
    filter === "all" ? true : filter === "overdue" ? r.overdueDays > 0 : r.overdueDays === 0
  );
  const list = category ? byTiming.filter((r) => (r.product.category || "سایر") === category) : byTiming;
  useImpressions(pharmacyId, list.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE), "reorder");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <RotateCw className="h-6 w-6 text-primary" /> یادآوری سفارش مجدد
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {toFa(list.length)} قلم که مرتب سفارش می‌دهید و زمان سفارش مجددشان رسیده یا تا دو هفته آینده می‌رسد.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {filters.map((f) => (
          <button
            key={f.value}
            onClick={() => { setFilter(f.value); setPage(0); }}
            className={`rounded-xl px-3.5 py-2 text-sm font-medium transition ${
              filter === f.value ? "bg-primary text-primary-foreground shadow-soft" : "border border-border bg-card text-muted-foreground hover:bg-accent"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <CategorySelect
        value={category}
        onChange={(value) => {
          setCategory(value);
          setPage(0);
        }}
        options={categoryOptions(byTiming)}
      />

      <ApiState
        query={reorders}
        isEmpty={() => list.length === 0}
        emptyText="در حال حاضر یادآوری سررسیدشده‌ای ندارید. یادآوری فقط برای محصولاتی ساخته می‌شود که مرتب سفارش می‌دهید."
      >
        {() => (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {list.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((r) => (
              <ReorderCard key={r.id} reminder={r} />
            ))}
          </div>
        )}
      </ApiState>

      <Pager page={page} pageCount={Math.ceil(list.length / PAGE_SIZE)} onChange={setPage} />
    </div>
  );
}
