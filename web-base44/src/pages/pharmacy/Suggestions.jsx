import React, { useState } from "react";
import { Sparkles } from "lucide-react";
import SuggestionCard from "@/components/pharmacy/SuggestionCard";
import SuggestionDetailModal from "@/components/pharmacy/SuggestionDetailModal";
import ApiState from "@/components/ApiState";
import Pager from "@/components/Pager";
import CategorySelect, { categoryOptions } from "@/components/CategorySelect";
import { useSuggestions } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { toFa } from "@/lib/format";
import { useImpressions } from "@/lib/feedback";

const filters = [
  { value: "all", label: "همه" },
  { value: "top", label: "بسیار پیشنهادی" },
  { value: "recommended", label: "پیشنهادی" },
  { value: "trending", label: "ترند اطراف" },
  { value: "frequent", label: "خرید پرتکرار" },
];

// Products per page (a full 3 x 3 grid).
const PAGE_SIZE = 9;

export default function Suggestions() {
  const [detail, setDetail] = useState(null);
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(0);
  const [category, setCategory] = useState("");
  const { pharmacyId } = usePharmacyId();
  // The 2 pages of regular suggestions the model rates most likely; reorder
  // reminders have their own page and are left out here.
  const suggestions = useSuggestions(pharmacyId, 2 * PAGE_SIZE);
  const regular = suggestions.data?.items.filter((s) => s.type === "regular") ?? [];
  const byLevel = filter === "all" ? regular : regular.filter((s) => s.level === filter);
  const list = category ? byLevel.filter((s) => (s.product.category || "سایر") === category) : byLevel;
  useImpressions(pharmacyId, list.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE), "suggestions");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <Sparkles className="h-6 w-6 text-primary" /> پیشنهادها
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {toFa(list.length)} پیشنهاد هوشمند برای داروخانه شما، مرتب از قوی‌ترین — هر پیشنهاد با دلیل قابل‌فهم توضیح داده شده است.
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
        options={categoryOptions(byLevel)}
      />

      <ApiState query={suggestions} isEmpty={() => list.length === 0} emptyText="پیشنهادی در این دسته وجود ندارد.">
        {() => (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {list.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((s) => (
              <SuggestionCard key={s.id} suggestion={s} onShowDetails={setDetail} />
            ))}
          </div>
        )}
      </ApiState>

      <Pager page={page} pageCount={Math.ceil(list.length / PAGE_SIZE)} onChange={setPage} />

      {detail && <SuggestionDetailModal suggestion={detail} onClose={() => setDetail(null)} />}
    </div>
  );
}
