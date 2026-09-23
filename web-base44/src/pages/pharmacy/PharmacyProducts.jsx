import React, { useMemo, useState } from "react";
import { Search } from "lucide-react";
import ProductCard from "@/components/ProductCard";
import { products, categories, toFa } from "@/data/demoData";

export default function PharmacyProducts() {
  const [query, setQuery] = useState("");
  const [cat, setCat] = useState("");
  const list = useMemo(() => {
    let l = [...products];
    if (cat) l = l.filter((p) => p.categoryId === cat);
    if (query.trim()) {
      const t = query.trim();
      l = l.filter((p) => p.name.includes(t) || p.generic.includes(t));
    }
    return l;
  }, [query, cat]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-foreground sm:text-2xl">محصولات</h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(list.length)} محصول قابل سفارش</p>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="جستجوی محصول..."
            className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
          />
        </div>
        <select value={cat} onChange={(e) => setCat(e.target.value)} className="rounded-xl border border-input bg-card px-3 py-2.5 text-sm outline-none focus:border-primary">
          <option value="">همه دسته‌ها</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
        {list.map((p) => (
          <ProductCard key={p.id} product={p} />
        ))}
      </div>
    </div>
  );
}