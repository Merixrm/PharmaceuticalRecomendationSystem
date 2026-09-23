import React, { useMemo, useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, SlidersHorizontal, X } from "lucide-react";
import ProductCard from "@/components/ProductCard";
import { products, categories, toFa } from "@/data/demoData";
import { cn } from "@/lib/utils";

const sortOptions = [
  { value: "popular", label: "محبوب‌ترین" },
  { value: "price-asc", label: "ارزان‌ترین" },
  { value: "price-desc", label: "گران‌ترین" },
  { value: "rating", label: "بیشترین امتیاز" },
];

export default function Products() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") || "";
  const cat = params.get("cat") || "";
  const [query, setQuery] = useState(q);
  const [sort, setSort] = useState("popular");
  const [showFilters, setShowFilters] = useState(false);

  useEffect(() => setQuery(q), [q]);

  const filtered = useMemo(() => {
    let list = [...products];
    if (cat) list = list.filter((p) => p.categoryId === cat);
    if (query.trim()) {
      const t = query.trim();
      list = list.filter((p) => p.name.includes(t) || p.generic.includes(t) || p.brand.includes(t));
    }
    if (sort === "price-asc") list.sort((a, b) => a.price - b.price);
    else if (sort === "price-desc") list.sort((a, b) => b.price - a.price);
    else if (sort === "rating") list.sort((a, b) => b.rating - a.rating);
    else list.sort((a, b) => b.popularity - a.popularity);
    return list;
  }, [cat, query, sort]);

  const activeCat = categories.find((c) => c.id === cat);

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-5">
        <h1 className="text-2xl font-extrabold text-foreground">محصولات</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {activeCat ? `دسته‌بندی: ${activeCat.name}` : "همه محصولات دارویی"} — {toFa(filtered.length)} محصول
        </p>
      </div>

      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && setParams({ q: query, ...(cat && { cat }) })}
            placeholder="جستجوی دارو، محصول یا برند..."
            className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
          />
        </div>
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="rounded-xl border border-input bg-card px-3 py-2.5 text-sm outline-none focus:border-primary"
        >
          {sortOptions.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <button
          onClick={() => setShowFilters((v) => !v)}
          className="flex items-center gap-1.5 rounded-xl border border-input bg-card px-3 py-2.5 text-sm lg:hidden"
        >
          <SlidersHorizontal className="h-4 w-4" /> فیلتر
        </button>
      </div>

      <div className="flex gap-5">
        <aside className={cn("w-56 shrink-0", showFilters ? "block" : "hidden lg:block")}>
          <div className="sticky top-20 rounded-2xl border border-border bg-card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-bold text-foreground">دسته‌بندی‌ها</h3>
              <button onClick={() => setParams({})} className="text-xs text-primary">پاک کردن</button>
            </div>
            <div className="space-y-1">
              <button
                onClick={() => setParams(q ? { q } : {})}
                className={cn("flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-sm transition", !cat ? "bg-accent font-bold text-primary" : "text-muted-foreground hover:bg-accent/50")}
              >
                همه
              </button>
              {categories.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setParams({ ...(q && { q }), cat: c.id })}
                  className={cn("flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-sm transition", cat === c.id ? "bg-accent font-bold text-primary" : "text-muted-foreground hover:bg-accent/50")}
                >
                  {c.name}
                  <span className="text-[11px]">{toFa(products.filter((p) => p.categoryId === c.id).length)}</span>
                </button>
              ))}
            </div>
          </div>
        </aside>

        <div className="flex-1">
          {filtered.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-border py-16 text-center">
              <p className="text-sm font-bold text-foreground">محصولی یافت نشد</p>
              <p className="mt-1 text-xs text-muted-foreground">عبارت یا فیلتر دیگری را امتحان کنید.</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
              {filtered.map((p) => (
                <ProductCard key={p.id} product={p} />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}