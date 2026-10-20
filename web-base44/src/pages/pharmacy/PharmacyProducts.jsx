import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, ChevronRight, ChevronLeft } from "lucide-react";
import ProductCard from "@/components/ProductCard";
import ApiState from "@/components/ApiState";
import CategorySelect from "@/components/CategorySelect";
import { useCategories, useProducts } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { toFa } from "@/lib/format";

const PAGE_SIZE = 24;

export default function PharmacyProducts() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlQuery = searchParams.get("query") || "";
  const [query, setQuery] = useState(urlQuery);
  const [page, setPage] = useState(0);
  const [category, setCategory] = useState("");

  // The header search box navigates here with ?query=...
  useEffect(() => {
    setQuery(urlQuery);
    setPage(0);
  }, [urlQuery]);

  const { pharmacyId } = usePharmacyId();
  const products = useProducts(query.trim(), PAGE_SIZE, page * PAGE_SIZE, { pharmacyId, category });
  const categories = useCategories();
  const categoryOptions = (categories.data?.items ?? []).map((c) => ({ name: c.name, count: c.productCount }));
  const total = products.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const updateQuery = (value) => {
    setQuery(value);
    setPage(0);
    setSearchParams(value.trim() ? { query: value.trim() } : {}, { replace: true });
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-foreground sm:text-2xl">محصولات</h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(total)} محصول قابل پیشنهاد، به ترتیب پرفروش‌ترین</p>
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          value={query}
          onChange={(e) => updateQuery(e.target.value)}
          placeholder="جستجوی محصول بر اساس نام، شناسه یا گروه ژنریک..."
          className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
        />
      </div>

      <CategorySelect
        value={category}
        onChange={(value) => {
          setCategory(value);
          setPage(0);
        }}
        options={categoryOptions}
      />

      <ApiState query={products} isEmpty={(d) => d.items.length === 0} emptyText="محصولی پیدا نشد.">
        {(data) => (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
            {data.items.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        )}
      </ApiState>

      {pageCount > 1 && (
        <div className="flex items-center justify-center gap-3">
          <button
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={page === 0}
            className="flex items-center gap-1 rounded-xl border border-border bg-card px-3 py-2 text-sm disabled:opacity-40"
          >
            <ChevronRight className="h-4 w-4" /> قبلی
          </button>
          <span className="text-sm text-muted-foreground">صفحه {toFa(page + 1)} از {toFa(pageCount)}</span>
          <button
            onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
            disabled={page >= pageCount - 1}
            className="flex items-center gap-1 rounded-xl border border-border bg-card px-3 py-2 text-sm disabled:opacity-40"
          >
            بعدی <ChevronLeft className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
