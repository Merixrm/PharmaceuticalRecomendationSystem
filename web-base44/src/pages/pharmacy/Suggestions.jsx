import React, { useState } from "react";
import { Sparkles } from "lucide-react";
import SuggestionCard from "@/components/pharmacy/SuggestionCard";
import SuggestionDetailModal from "@/components/pharmacy/SuggestionDetailModal";
import ApiState from "@/components/ApiState";
import { useSuggestions } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { toFa } from "@/lib/format";

const filters = [
  { value: "all", label: "همه" },
  { value: "top", label: "بسیار پیشنهادی" },
  { value: "recommended", label: "پیشنهادی" },
  { value: "trending", label: "ترند اطراف" },
  { value: "frequent", label: "خرید پرتکرار" },
];

export default function Suggestions() {
  const [detail, setDetail] = useState(null);
  const [filter, setFilter] = useState("all");
  const { pharmacyId } = usePharmacyId();
  const suggestions = useSuggestions(pharmacyId);

  // Reorder reminders have their own page; this page shows regular suggestions.
  const regular = suggestions.data?.items.filter((s) => s.type === "regular") ?? [];
  const list = filter === "all" ? regular : regular.filter((s) => s.level === filter);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <Sparkles className="h-6 w-6 text-primary" /> پیشنهادها
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {toFa(list.length)} پیشنهاد هوشمند برای داروخانه شما — هر پیشنهاد با دلیل قابل‌فهم توضیح داده شده است.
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

      <ApiState query={suggestions} isEmpty={() => list.length === 0} emptyText="پیشنهادی در این دسته وجود ندارد.">
        {() => (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {list.map((s) => (
              <SuggestionCard key={s.id} suggestion={s} onShowDetails={setDetail} />
            ))}
          </div>
        )}
      </ApiState>

      {detail && <SuggestionDetailModal suggestion={detail} onClose={() => setDetail(null)} />}
    </div>
  );
}
