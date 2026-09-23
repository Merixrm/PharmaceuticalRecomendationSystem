import React from "react";
import { TrendingUp, MapPin, BarChart3 } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import {
  nearbyTrends,
  nearbyCategoryTrend,
  getProduct,
  toFa,
} from "@/data/demoData";

function MiniBar({ value }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${value}%` }} />
      </div>
      <span className="w-10 text-left text-xs font-bold text-foreground">{toFa(value)}٪</span>
    </div>
  );
}

export default function NearbyTrends() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <TrendingUp className="h-6 w-6 text-primary" /> روندهای اطراف
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">رفتار خرید داروخانه‌های نزدیک شما — اطلاعات تجمیعی و غیرشخصی</p>
      </div>

      {/* خلاصه منطقه */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><MapPin className="h-5 w-5" /></span>
          <p className="mt-3 text-2xl font-semibold text-foreground">۱ کیلومتر</p>
          <p className="text-xs text-muted-foreground">شعاع بررسی</p>
        </div>
        <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><TrendingUp className="h-5 w-5" /></span>
          <p className="mt-3 text-2xl font-semibold text-foreground">+{toFa(12)}٪</p>
          <p className="text-xs text-muted-foreground">رشد این ماه</p>
        </div>
        <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><BarChart3 className="h-5 w-5" /></span>
          <p className="mt-3 text-2xl font-semibold text-foreground">{toFa(28)}</p>
          <p className="text-xs text-muted-foreground">داروخانه بررسی‌شده</p>
        </div>
      </div>

      {/* روندهای دسته‌بندی */}
      <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
        <h3 className="text-sm font-bold text-foreground">محبوبیت دسته‌بندی‌ها در منطقه شما</h3>
        <p className="mt-1 text-xs text-muted-foreground">درصد داروخانه‌های نزدیک که این دسته را خریداری کرده‌اند</p>
        <div className="mt-4 space-y-3">
          {nearbyCategoryTrend.map((c) => (
            <div key={c.name}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-muted-foreground">{c.name}</span>
              </div>
              <MiniBar value={c.value} />
            </div>
          ))}
        </div>
      </div>

      {/* رتبه‌بندی محصولات */}
      <div>
        <h3 className="mb-3 text-sm font-bold text-foreground">محبوب‌ترین محصولات در اطراف شما</h3>
        <div className="space-y-2.5">
          {nearbyTrends.map((t, idx) => {
            const p = getProduct(t.productId);
            if (!p) return null;
            return (
              <div key={t.id} className="flex items-center gap-3 rounded-2xl border border-border bg-card p-3 shadow-soft">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-sm font-semibold text-primary">{toFa(idx + 1)}</span>
                <ProductImage product={p} size={48} />
                <div className="min-w-0 flex-1">
                  <p className="line-clamp-1 text-sm font-bold text-foreground">{p.name}</p>
                  <p className="text-[11px] text-muted-foreground">{t.label}</p>
                </div>
                <div className="w-24 shrink-0">
                  <MiniBar value={t.percent} />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}