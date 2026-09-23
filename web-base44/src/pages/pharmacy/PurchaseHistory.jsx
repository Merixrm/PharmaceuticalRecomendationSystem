import React, { useMemo, useState } from "react";
import { History, RotateCw, Search, Filter } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import { purchaseHistory, getProduct, formatPrice, toFa } from "@/data/demoData";

const filterOptions = [
  { value: "all", label: "همه" },
  { value: "date", label: "تاریخ" },
  { value: "product", label: "محصول" },
];

export default function PurchaseHistory() {
  const [query, setQuery] = useState("");
  const list = useMemo(() => {
    if (!query.trim()) return purchaseHistory;
    const t = query.trim();
    return purchaseHistory.filter((o) => {
      const names = o.products.map((id) => getProduct(id)?.name || "").join(" ");
      return o.number.includes(t) || names.includes(t);
    });
  }, [query]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <History className="h-6 w-6 text-primary" /> تاریخچه خرید
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(list.length)} سفارش قبلی</p>
      </div>

      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="جستجو بر اساس شماره سفارش یا محصول..."
          className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
        />
      </div>

      <div className="space-y-4">
        {list.map((o) => (
          <div key={o.id} className="rounded-2xl border border-border bg-card p-4 shadow-soft">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><History className="h-5 w-5" /></span>
                <div>
                  <p className="text-sm font-bold text-foreground">{o.number}</p>
                  <p className="text-xs text-muted-foreground">{o.date}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-bold text-emerald-600">{o.status}</span>
                <span className="text-xs text-muted-foreground">{toFa(o.items)} قلم</span>
                <span className="text-sm font-semibold text-primary">{formatPrice(o.total)}</span>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {o.products.map((pid) => {
                const p = getProduct(pid);
                if (!p) return null;
                return (
                  <div key={pid} className="flex items-center gap-2 rounded-xl bg-muted/40 p-2">
                    <ProductImage product={p} size={36} />
                    <div>
                      <p className="line-clamp-1 text-xs font-bold text-foreground">{p.name}</p>
                      <p className="text-[11px] text-muted-foreground">{p.generic}</p>
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="mt-3 flex justify-end">
              <button className="flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-sm font-bold text-primary-foreground transition hover:opacity-90">
                <RotateCw className="h-4 w-4" /> خرید مجدد
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}