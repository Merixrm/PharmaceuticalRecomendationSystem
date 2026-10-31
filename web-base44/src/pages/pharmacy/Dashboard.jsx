import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Sparkles, RotateCw, ShoppingCart, TrendingUp, ChevronLeft } from "lucide-react";
import SuggestionCard from "@/components/pharmacy/SuggestionCard";
import SuggestionDetailModal from "@/components/pharmacy/SuggestionDetailModal";
import ReorderCard from "@/components/pharmacy/ReorderCard";
import SectionHeader from "@/components/SectionHeader";
import ApiState from "@/components/ApiState";
import { useHistory, useNearbyTrends, useReorders, useSuggestions } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { useCart } from "@/lib/cart-context";
import { faDigits, formatDate, formatPrice, toFa } from "@/lib/format";
import { useImpressions } from "@/lib/feedback";

export default function Dashboard() {
  const [detail, setDetail] = useState(null);
  const { pharmacyId } = usePharmacyId();
  const cart = useCart();
  const suggestions = useSuggestions(pharmacyId);
  const reorders = useReorders(pharmacyId);
  const history = useHistory(pharmacyId, 5);
  const trends = useNearbyTrends(pharmacyId, 3);

  const regular = suggestions.data?.items.filter((s) => s.type === "regular") ?? [];
  useImpressions(pharmacyId, [...regular.slice(0, 3), ...(reorders.data?.items ?? []).slice(0, 2)], "dashboard");
  const statCards = [
    { key: "suggestions", label: "محصولات پیشنهادی", value: suggestions.data ? regular.length : null, icon: Sparkles, color: "#0d9488", to: "/suggestions" },
    { key: "reorder", label: "یادآوری سفارش مجدد", value: reorders.data?.items.length, icon: RotateCw, color: "#f59e0b", to: "/reorder" },
    { key: "cartItems", label: "آیتم‌های سبد فعلی", value: cart.items.length, icon: ShoppingCart, color: "#2563eb", to: "/new-order" },
    { key: "nearby", label: "داروخانه‌های نزدیک", value: trends.data?.neighborCount, icon: TrendingUp, color: "#9333ea", to: "/trends" },
  ];

  return (
    <div className="space-y-6">
      {/* خلاصه */}
      <div>
        <h1 className="text-lg font-semibold text-foreground sm:text-xl">داشبورد داروخانه</h1>
        <p className="mt-1 text-sm text-muted-foreground">خلاصه‌ای از وضعیت سفارش، پیشنهادها و یادآوری‌های شما</p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {statCards.map((s) => {
          const Icon = s.icon;
          return (
            <Link
              key={s.key}
              to={s.to}
              className="group rounded-2xl border border-border bg-card p-3 shadow-soft transition hover:-translate-y-0.5 hover:shadow-card"
            >
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: `${s.color}1a`, color: s.color }}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="text-xs text-muted-foreground">{s.label}</span>
              </div>
              <p className="mt-2 text-xl font-bold text-foreground">{toFa(s.value)}</p>
            </Link>
          );
        })}
      </div>

      {/* پیشنهادهای ویژه */}
      <div className="rounded-3xl border border-border bg-card p-5 shadow-soft">
        <div className="mb-5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/10 text-primary"><Sparkles className="h-5 w-5" /></span>
            <div>
              <h2 className="text-base font-semibold text-foreground">پیشنهادهای ویژه برای داروخانه شما</h2>
              <p className="text-xs text-muted-foreground">بر اساس سابقه خرید، رفتار اطراف و محبوبیت محصولات</p>
            </div>
          </div>
          <Link to="/suggestions" className="flex shrink-0 items-center gap-1 text-sm text-primary">
            همه پیشنهادها <ChevronLeft className="h-4 w-4" />
          </Link>
        </div>
        <ApiState query={suggestions} isEmpty={() => regular.length === 0} emptyText="پیشنهادی برای این داروخانه پیدا نشد.">
          {() => (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {regular.slice(0, 3).map((s) => (
                <SuggestionCard key={s.id} suggestion={s} onShowDetails={setDetail} page="dashboard" />
              ))}
            </div>
          )}
        </ApiState>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* یادآوری سفارش مجدد */}
        <div className="lg:col-span-2">
          <SectionHeader title="یادآوری سفارش مجدد" subtitle="زمان سفارش دوباره این محصولات فرا رسیده است" to="/reorder" />
          <ApiState query={reorders} isEmpty={(d) => d.items.length === 0} emptyText="در حال حاضر یادآوری سررسیدشده‌ای ندارید.">
            {(data) => (
              <div className="grid gap-3 sm:grid-cols-2">
                {data.items.slice(0, 2).map((r) => (
                  <ReorderCard key={r.id} reminder={r} page="dashboard" />
                ))}
              </div>
            )}
          </ApiState>
        </div>

        {/* خریدهای اخیر */}
        <div>
          <SectionHeader title="خریدهای اخیر" to="/history" />
          <ApiState query={history} isEmpty={(d) => d.items.length === 0} emptyText="خریدی ثبت نشده است.">
            {(data) => (
              <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                {data.items.map((order) => (
                  <div key={order.id} className="flex items-center justify-between border-b border-border py-2.5 last:border-0">
                    <div className="min-w-0">
                      <p className="line-clamp-1 text-sm text-foreground">فاکتور {faDigits(order.id)}</p>
                      <p className="text-xs text-muted-foreground">{formatDate(order.date)} • {toFa(order.itemCount)} قلم</p>
                    </div>
                    <span className="text-xs font-semibold text-primary">
                      {order.totalPrice !== null ? formatPrice(order.totalPrice) : `${toFa(order.totalQty)} عدد`}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </ApiState>
        </div>
      </div>

      {/* روندهای اطراف */}
      <div>
        <SectionHeader title="روند داروخانه‌های اطراف" subtitle="گروه‌های دارویی پرطرفدار در منطقه شما" to="/trends" />
        <ApiState
          query={trends}
          isEmpty={(d) => d.hidden || d.items.length === 0}
          emptyText={trends.data?.hidden
            ? "تعداد داروخانه‌های نزدیک برای نمایش روند منطقه کافی نیست."
            : "روندی برای نمایش وجود ندارد."}
        >
          {(data) => (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {data.items.map((t) => (
                <div key={t.genericId} className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                  <div className="flex items-center gap-2 text-primary">
                    <TrendingUp className="h-4 w-4" />
                    <span className="text-xs font-semibold">در {toFa(t.orderPercent)}٪ سفارش‌های منطقه</span>
                  </div>
                  <p className="mt-2 line-clamp-1 text-sm text-foreground">{t.product.name}</p>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${t.barPercent}%` }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </ApiState>
      </div>

      {detail && <SuggestionDetailModal suggestion={detail} onClose={() => setDetail(null)} />}
    </div>
  );
}
