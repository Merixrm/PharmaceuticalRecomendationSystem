import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Sparkles, RotateCw, ShoppingCart, TrendingUp, ChevronLeft } from "lucide-react";
import SuggestionCard from "@/components/pharmacy/SuggestionCard";
import SuggestionDetailModal from "@/components/pharmacy/SuggestionDetailModal";
import ReorderCard from "@/components/pharmacy/ReorderCard";
import SectionHeader from "@/components/SectionHeader";
import {
  pharmacySuggestions,
  reorderReminders,
  recentPurchases,
  nearbyTrends,
  pharmacyStats,
  getProduct,
  formatPrice,
  toFa,
} from "@/data/demoData";

const statCards = [
  { key: "suggestions", label: "محصولات پیشنهادی", value: pharmacyStats.suggestions, icon: Sparkles, color: "#0d9488", to: "/suggestions" },
  { key: "reorder", label: "یادآوری سفارش مجدد", value: pharmacyStats.reorder, icon: RotateCw, color: "#f59e0b", to: "/reorder" },
  { key: "cartItems", label: "آیتم‌های سبد فعلی", value: pharmacyStats.cartItems, icon: ShoppingCart, color: "#2563eb", to: "/new-order" },
  { key: "nearbyTrend", label: "روند داروخانه‌های نزدیک", value: pharmacyStats.nearbyTrend, icon: TrendingUp, color: "#9333ea", to: "/trends" },
];

export default function Dashboard() {
  const [detail, setDetail] = useState(null);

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
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {pharmacySuggestions.slice(0, 3).map((s) => (
            <SuggestionCard key={s.id} suggestion={s} onShowDetails={setDetail} />
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* یادآوری سفارش مجدد */}
        <div className="lg:col-span-2">
          <SectionHeader title="یادآوری سفارش مجدد" subtitle="زمان سفارش دوباره این محصولات فرا رسیده است" to="/reorder" />
          <div className="grid gap-3 sm:grid-cols-2">
            {reorderReminders.slice(0, 2).map((r) => (
              <ReorderCard key={r.id} reminder={r} />
            ))}
          </div>
        </div>

        {/* خریدهای اخیر */}
        <div>
          <SectionHeader title="خریدهای اخیر" to="/history" />
          <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
            {recentPurchases.map((rp) => {
              const p = getProduct(rp.productId);
              return (
                <div key={rp.id} className="flex items-center justify-between border-b border-border py-2.5 last:border-0">
                  <div className="min-w-0">
                    <p className="line-clamp-1 text-sm text-foreground">{p.name}</p>
                    <p className="text-xs text-muted-foreground">{rp.date} • {toFa(rp.qty)} عدد</p>
                  </div>
                  <span className="text-xs font-semibold text-primary">{formatPrice(rp.total)}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* روندهای اطراف */}
      <div>
        <SectionHeader title="روند داروخانه‌های اطراف" subtitle="محصولات پرطرفدار در منطقه شما" to="/trends" />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {nearbyTrends.slice(0, 3).map((t) => {
            const p = getProduct(t.productId);
            return (
              <div key={t.id} className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                <div className="flex items-center gap-2 text-primary">
                  <TrendingUp className="h-4 w-4" />
                  <span className="text-xs font-semibold">{t.label}</span>
                </div>
                <p className="mt-2 line-clamp-1 text-sm text-foreground">{p.name}</p>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted">
                  <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${t.percent}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {detail && <SuggestionDetailModal suggestion={detail} onClose={() => setDetail(null)} />}
    </div>
  );
}