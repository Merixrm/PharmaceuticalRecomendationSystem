import React, { useMemo, useState } from "react";
import { Search, Trash2, Sparkles, X, Check, Plus, RefreshCw, Info } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import QuantitySelector from "@/components/QuantitySelector";
import {
  products,
  pharmacySuggestions,
  nearbyTrends,
  suggestionReasons,
  suggestionLevels,
  getProduct,
  formatPrice,
  toFa,
} from "@/data/demoData";
import { useCart } from "@/lib/cart-context";
import { cn } from "@/lib/utils";

function MiniSuggestion({ product, reasonKey, level = "recommended", onDismiss, onAdd }) {
  const cart = useCart();
  const inCart = cart.items.some((i) => i.productId === product.id);
  const lvl = suggestionLevels[level];
  return (
    <div className="flex items-center gap-3 rounded-xl border border-border bg-card p-3 shadow-soft">
      <ProductImage product={product} size={56} />
      <div className="min-w-0 flex-1">
        <span className="rounded-full px-2 py-0.5 text-[10px] font-bold" style={{ background: lvl.bg, color: lvl.color }}>{lvl.label}</span>
        <p className="mt-1 line-clamp-1 text-sm font-bold text-foreground">{product.name}</p>
        <p className="text-[11px] text-muted-foreground">{suggestionReasons[reasonKey]}</p>
      </div>
      <div className="flex flex-col items-center gap-1.5">
        <button
          onClick={() => onAdd(product.id)}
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
  const [query, setQuery] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [hidden, setHidden] = useState([]);
  const { refreshKey } = cart;

  const searchResults = useMemo(() => {
    if (!query.trim()) return [];
    return products.filter((p) => p.name.includes(query) || p.generic.includes(query)).slice(0, 6);
  }, [query]);

  const cartItems = cart.items.map((i) => ({ ...i, product: getProduct(i.productId) })).filter((i) => i.product);
  const total = cartItems.reduce((s, i) => s + i.product.price * i.qty, 0);

  // پیشنهادها بر اساس سبد فعلی
  const cartProductIds = cart.items.map((i) => i.productId);
  const completeSuggestions = products.filter((p) => !cartProductIds.includes(p.id) && p.popularity > 65).slice(0, 3);
  const historySuggestions = products.filter((p) => ["p1", "p4", "p7", "p10", "p13"].includes(p.id) && !cartProductIds.includes(p.id)).slice(0, 3);
  const nearbySuggestions = nearbyTrends.map((t) => getProduct(t.productId)).filter((p) => p && !cartProductIds.includes(p.id)).slice(0, 3);
  const togetherSuggestions = products.slice(10, 14).filter((p) => !cartProductIds.includes(p.id)).slice(0, 3);

  const triggerRefresh = () => {
    setRefreshing(true);
    setTimeout(() => setRefreshing(false), 700);
  };

  // وقتی سبد تغییر می‌کند، به‌روزرسانی را شبیه‌سازی کن
  React.useEffect(() => {
    triggerRefresh();
  }, [refreshKey]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-foreground sm:text-2xl">سفارش جدید</h1>
          <p className="mt-1 text-sm text-muted-foreground">محصولات را اضافه کنید — پیشنهادها به‌صورت زنده به‌روزرسانی می‌شوند</p>
        </div>
        <button onClick={triggerRefresh} className="flex items-center gap-1.5 rounded-xl border border-border bg-card px-3 py-2 text-sm font-medium text-muted-foreground transition hover:bg-accent">
          <RefreshCw className={cn("h-4 w-4", refreshing && "animate-spin")} /> به‌روزرسانی پیشنهادها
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
              placeholder="جستجوی محصول برای افزودن..."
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
                    <button onClick={() => cart.addItem(p.id, 1)} className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground"><Plus className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* فهرست سفارش */}
          <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
            <h3 className="mb-3 text-sm font-bold text-foreground">اقلام سفارش ({toFa(cartItems.length)})</h3>
            {cartItems.length === 0 ? (
              <div className="flex flex-col items-center py-8 text-center">
                <p className="text-sm text-muted-foreground">هنوز محصولی به سفارش اضافه نشده است.</p>
                <p className="mt-1 text-xs text-muted-foreground">از جستجو یا پیشنهادهای کناری استفاده کنید.</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {cartItems.map((i) => (
                  <div key={i.productId} className="flex items-center gap-3 rounded-xl bg-muted/40 p-2.5">
                    <ProductImage product={i.product} size={52} />
                    <div className="min-w-0 flex-1">
                      <p className="line-clamp-1 text-sm font-bold text-foreground">{i.product.name}</p>
                      <p className="text-[11px] text-muted-foreground">{i.product.generic}</p>
                      <p className="mt-0.5 text-xs font-bold text-primary">{formatPrice(i.product.price * i.qty)}</p>
                    </div>
                    <QuantitySelector value={i.qty} onChange={(q) => cart.setQty(i.productId, q)} size="sm" />
                    <button onClick={() => cart.removeItem(i.productId)} className="flex h-9 w-9 items-center justify-center rounded-lg text-muted-foreground transition hover:bg-rose-50 hover:text-rose-500">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
            {cartItems.length > 0 && (
              <div className="mt-4 flex items-center justify-between border-t border-border pt-4">
                <span className="text-sm text-muted-foreground">جمع کل سفارش</span>
                <span className="text-lg font-semibold text-primary">{formatPrice(total)}</span>
              </div>
            )}
          </div>
        </div>

        {/* ستون پیشنهادها */}
        <div className={cn("space-y-4 transition-opacity", refreshing && "opacity-50")}>
          <div className="flex items-center gap-2 rounded-2xl bg-primary/5 px-4 py-2.5 text-primary">
            <Sparkles className="h-4 w-4" />
            <span className="text-sm font-bold">پیشنهادهای هوشمند</span>
            {refreshing && <RefreshCw className="ms-auto h-4 w-4 animate-spin" />}
          </div>

          <SuggestionSection title="پیشنهاد برای تکمیل سفارش" subtitle="بر اساس اقلام سبد فعلی شما">
            {completeSuggestions.filter((p) => !hidden.includes(`c-${p.id}`)).map((p) => (
              <MiniSuggestion key={p.id} product={p} reasonKey="cartTogether" level="recommended"
                onDismiss={() => setHidden((h) => [...h, `c-${p.id}`])}
                onAdd={(id) => cart.addItem(id, 1)} />
            ))}
          </SuggestionSection>

          <SuggestionSection title="بر اساس سابقه خرید داروخانه شما" subtitle="محصولاتی که قبلاً سفارش داده‌اید">
            {historySuggestions.filter((p) => !hidden.includes(`h-${p.id}`)).map((p) => (
              <MiniSuggestion key={p.id} product={p} reasonKey="frequentBuy" level="frequent"
                onDismiss={() => setHidden((h) => [...h, `h-${p.id}`])}
                onAdd={(id) => cart.addItem(id, 1)} />
            ))}
          </SuggestionSection>

          <SuggestionSection title="محبوب در داروخانه‌های نزدیک" subtitle="ترند منطقه شما">
            {nearbySuggestions.filter((p) => !hidden.includes(`n-${p.id}`)).map((p) => (
              <MiniSuggestion key={p.id} product={p} reasonKey="nearbyPopular" level="trending"
                onDismiss={() => setHidden((h) => [...h, `n-${p.id}`])}
                onAdd={(id) => cart.addItem(id, 1)} />
            ))}
          </SuggestionSection>

          <SuggestionSection title="خریدهای پرتکرار باهم" subtitle="معمولاً با هم سفارش داده می‌شوند">
            {togetherSuggestions.filter((p) => !hidden.includes(`t-${p.id}`)).map((p) => (
              <MiniSuggestion key={p.id} product={p} reasonKey="cartTogether" level="top"
                onDismiss={() => setHidden((h) => [...h, `t-${p.id}`])}
                onAdd={(id) => cart.addItem(id, 1)} />
            ))}
          </SuggestionSection>

          <button
            onClick={() => cart.addMany([...completeSuggestions, ...historySuggestions, ...nearbySuggestions].map((p) => p.id))}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary py-3 text-sm font-bold text-primary-foreground transition hover:opacity-90"
          >
            <Plus className="h-4 w-4" /> افزودن همه پیشنهادها
          </button>
        </div>
      </div>
    </div>
  );
}