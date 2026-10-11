import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { History, RotateCw, Search, ChevronRight, ChevronLeft } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import ApiState from "@/components/ApiState";
import { useHistory } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { useCart } from "@/lib/cart-context";
import { faDigits, formatDate, formatPrice, toFa } from "@/lib/format";

const PAGE_SIZE = 10;

export default function PurchaseHistory() {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const { pharmacyId } = usePharmacyId();
  const cart = useCart();
  const navigate = useNavigate();
  const history = useHistory(pharmacyId, PAGE_SIZE, page * PAGE_SIZE);

  const total = history.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // Search filters the invoices of the current page by invoice number or product.
  const list = useMemo(() => {
    const orders = history.data?.items ?? [];
    const t = query.trim();
    if (!t) return orders;
    return orders.filter((o) =>
      String(o.id).includes(t) ||
      faDigits(o.id).includes(t) ||
      o.lines.some((l) => l.product.name.includes(t) || String(l.product.id).includes(t))
    );
  }, [history.data, query]);

  const reorder = (order) => {
    order.lines.forEach((line) => cart.addItem(line.product, line.qty));
    navigate("/new-order");
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <History className="h-6 w-6 text-primary" /> تاریخچه خرید
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(total)} فاکتور قبلی</p>
      </div>

      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="جستجو در این صفحه بر اساس شماره فاکتور یا محصول..."
          className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
        />
      </div>

      <ApiState query={history} isEmpty={() => list.length === 0} emptyText="فاکتوری پیدا نشد.">
        {() => (
          <div className="space-y-4">
            {list.map((o) => (
              <div key={o.id} className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
                  <div className="flex items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><History className="h-5 w-5" /></span>
                    <div>
                      <p className="text-sm font-bold text-foreground">فاکتور {faDigits(o.id)}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatDate(o.date)}
                        {o.status && <span className="ms-2 rounded-full bg-accent px-2 py-0.5 text-[11px] text-accent-foreground">{o.status}</span>}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-xs text-muted-foreground">{toFa(o.itemCount)} قلم • {toFa(o.totalQty)} عدد</span>
                    {o.totalPrice !== null && <span className="text-sm font-semibold text-primary">{formatPrice(o.totalPrice)}</span>}
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {o.lines.map((line) => (
                    <div key={line.product.id} className="flex items-center gap-2 rounded-xl bg-muted/40 p-2">
                      <ProductImage product={line.product} size={36} />
                      <div>
                        <p className="line-clamp-1 text-xs font-bold text-foreground">{line.product.name}</p>
                        <p className="text-[11px] text-muted-foreground">{toFa(line.qty)} عدد</p>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex justify-end">
                  <button onClick={() => reorder(o)} className="flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-sm font-bold text-primary-foreground transition hover:opacity-90">
                    <RotateCw className="h-4 w-4" /> خرید مجدد
                  </button>
                </div>
              </div>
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
            <ChevronRight className="h-4 w-4" /> جدیدتر
          </button>
          <span className="text-sm text-muted-foreground">صفحه {toFa(page + 1)} از {toFa(pageCount)}</span>
          <button
            onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
            disabled={page >= pageCount - 1}
            className="flex items-center gap-1 rounded-xl border border-border bg-card px-3 py-2 text-sm disabled:opacity-40"
          >
            قدیمی‌تر <ChevronLeft className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
