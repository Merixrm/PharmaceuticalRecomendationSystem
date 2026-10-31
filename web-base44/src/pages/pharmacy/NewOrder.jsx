import React, { useState } from "react";
import { Search, Trash2, Sparkles, X, Check, Plus, RefreshCw } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import QuantitySelector from "@/components/QuantitySelector";
import ApiState from "@/components/ApiState";
import { useCrossSell, useProducts } from "@/api/recommender";
import { crossSellSections, suggestionReasons, suggestionLevels } from "@/lib/recommendation-labels";
import { formatPrice, toFa } from "@/lib/format";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { useCart } from "@/lib/cart-context";
import { cn } from "@/lib/utils";
import { logEvent, useImpressions } from "@/lib/feedback";
import VoteButtons from "@/components/pharmacy/VoteButtons";

function MiniSuggestion({ suggestion, onDismiss }) {
  const cart = useCart();
  const { pharmacyId } = usePharmacyId();
  const { product } = suggestion;
  const inCart = cart.items.some((i) => i.productId === product.id);
  const lvl = suggestionLevels[suggestion.level] || suggestionLevels.recommended;
  return (
    <div className="flex items-center gap-3 rounded-xl border border-border bg-card p-3 shadow-soft">
      <ProductImage product={product} size={56} />
      <div className="min-w-0 flex-1">
        <span className="rounded-full px-2 py-0.5 text-[10px] font-bold" style={{ background: lvl.bg, color: lvl.color }}>{lvl.label}</span>
        <p className="mt-1 line-clamp-1 text-sm font-bold text-foreground">{product.name}</p>
        <p className="text-[11px] leading-5 text-muted-foreground">{suggestion.reasonTexts?.[0] ?? suggestionReasons[suggestion.reasons[0]]}</p>
        <div className="mt-1"><VoteButtons suggestion={suggestion} page="new_order" size="sm" /></div>
      </div>
      <div className="flex flex-col items-center gap-1.5">
        <button
          onClick={() => {
            cart.addItem(product, 1);
            logEvent(pharmacyId, suggestion, "add_to_cart", "new_order");
          }}
          className={cn("flex h-9 w-9 items-center justify-center rounded-lg transition", inCart ? "bg-emerald-50 text-emerald-600" : "bg-primary text-primary-foreground hover:opacity-90")}
        >
          {inCart ? <Check className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
        </button>
        <button onClick={onDismiss} className="text-muted-foreground transition hover:text-rose-500" aria-label="عدم نمایش">
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function SuggestionSection({ title, subtitle, children }) {
  return (
    <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
      <div className="mb-3 flex items-center gap-2">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 text-primary"><Sparkles className="h-4 w-4" /></span>
        <div>
          <h3 className="text-sm font-bold text-foreground">{title}</h3>
          <p className="text-[11px] text-muted-foreground">{subtitle}</p>
        </div>
      </div>
      <div className="space-y-2.5">{children}</div>
    </div>
  );
}

export default function NewOrder() {
  const cart = useCart();
  const { pharmacyId } = usePharmacyId();
  const [query, setQuery] = useState("");
  const [hidden, setHidden] = useState([]);

  const search = useProducts(query.trim(), 6, 0, { pharmacyId, enabled: query.trim().length > 0 });
  const searchResults = query.trim() ? search.data?.items ?? [] : [];

  // Suggestions are recomputed by the engine every time the basket changes.
  const crossSell = useCrossSell(pharmacyId, cart.items.map((i) => i.productId), 12);
  const visible = (crossSell.data?.items ?? []).filter((s) => !hidden.includes(s.id));
  useImpressions(pharmacyId, visible, "new_order");
  const sections = crossSellSections
    .map((section) => ({ ...section, items: visible.filter((s) => s.section === section.key) }))
    .filter((section) => section.items.length > 0);

  const total = cart.items.every((i) => i.product.price !== null && i.product.price !== undefined)
    ? cart.items.reduce((s, i) => s + i.product.price * i.qty, 0)
    : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-foreground sm:text-2xl">سفارش جدید</h1>
          <p className="mt-1 text-sm text-muted-foreground">محصولات را اضافه کنید — پیشنهادها به‌صورت زنده به‌روزرسانی می‌شوند</p>
        </div>
        <button onClick={() => crossSell.refetch()} className="flex items-center gap-1.5 rounded-xl border border-border bg-card px-3 py-2 text-sm font-medium text-muted-foreground transition hover:bg-accent">
          <RefreshCw className={cn("h-4 w-4", crossSell.isFetching && "animate-spin")} /> به‌روزرسانی پیشنهادها
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* بخش اصلی */}
        <div className="space-y-4 lg:col-span-2">
          {/* جستجو */}
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="جستجوی محصول (نام یا شناسه) برای افزودن..."
              className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
            />
          </div>

          {searchResults.length > 0 && (
            <div className="rounded-2xl border border-border bg-card p-3 shadow-soft">
              <p className="mb-2 px-1 text-xs font-bold text-muted-foreground">نتایج جستجو</p>
              <div className="space-y-2">
                {searchResults.map((p) => (
                  <div key={p.id} className="flex items-center gap-3 rounded-xl bg-muted/40 p-2.5">
                    <ProductImage product={p} size={48} />
                    <div className="min-w-0 flex-1">
                      <p className="line-clamp-1 text-sm font-bold text-foreground">{p.name}</p>
                      <p className="text-[11px] text-muted-foreground">{formatPrice(p.price)}</p>
                    </div>
                    <button onClick={() => cart.addItem(p, 1)} className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground"><Plus className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* فهرست سفارش */}
          <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
            <h3 className="mb-3 text-sm font-bold text-foreground">اقلام سفارش ({toFa(cart.items.length)})</h3>
            {cart.items.length === 0 ? (
              <div className="flex flex-col items-center py-8 text-center">
                <p className="text-sm text-muted-foreground">هنوز محصولی به سفارش اضافه نشده است.</p>
                <p className="mt-1 text-xs text-muted-foreground">از جستجو یا پیشنهادهای کناری استفاده کنید.</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {cart.items.map((i) => (
                  <div key={i.productId} className="flex items-center gap-3 rounded-xl bg-muted/40 p-2.5">
                    <ProductImage product={i.product} size={52} />
                    <div className="min-w-0 flex-1">
                      <p className="line-clamp-1 text-sm font-bold text-foreground">{i.product.name}</p>
                      {i.product.generic && <p className="text-[11px] text-muted-foreground">{i.product.generic}</p>}
                      <p className="mt-0.5 text-xs font-bold text-primary">
                        {i.product.price !== null && i.product.price !== undefined ? formatPrice(i.product.price * i.qty) : formatPrice(null)}
                      </p>
                    </div>
                    <QuantitySelector value={i.qty} onChange={(q) => cart.setQty(i.productId, q)} size="sm" />
                    <button onClick={() => cart.removeItem(i.productId)} className="flex h-9 w-9 items-center justify-center rounded-lg text-muted-foreground transition hover:bg-rose-50 hover:text-rose-500">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
            {cart.items.length > 0 && (
              <div className="mt-4 flex items-center justify-between border-t border-border pt-4">
                <span className="text-sm text-muted-foreground">جمع کل سفارش</span>
                <span className="text-lg font-semibold text-primary">{formatPrice(total)}</span>
              </div>
            )}
          </div>
        </div>

        {/* ستون پیشنهادها */}
        <div className={cn("space-y-4 transition-opacity", crossSell.isFetching && crossSell.data && "opacity-50")}>
          <div className="flex items-center gap-2 rounded-2xl bg-primary/5 px-4 py-2.5 text-primary">
            <Sparkles className="h-4 w-4" />
            <span className="text-sm font-bold">پیشنهادهای هوشمند</span>
            {crossSell.isFetching && <RefreshCw className="ms-auto h-4 w-4 animate-spin" />}
          </div>

          <ApiState query={crossSell} isEmpty={() => sections.length === 0} emptyText="پیشنهادی برای این سبد وجود ندارد.">
            {() => (
              <>
                {sections.map((section) => (
                  <SuggestionSection key={section.key} title={section.title} subtitle={section.subtitle}>
                    {section.items.map((s) => (
                      <MiniSuggestion key={s.id} suggestion={s} onDismiss={() => setHidden((h) => [...h, s.id])} />
                    ))}
                  </SuggestionSection>
                ))}

                <button
                  onClick={() => cart.addMany(visible.map((s) => s.product))}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary py-3 text-sm font-bold text-primary-foreground transition hover:opacity-90"
                >
                  <Plus className="h-4 w-4" /> افزودن همه پیشنهادها
                </button>
              </>
            )}
          </ApiState>
        </div>
      </div>
    </div>
  );
}
