import React, { useState } from "react";
import { TrendingUp, MapPin, BarChart3, ShieldCheck, Sparkles, ArrowUp, ArrowDown } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import ApiState from "@/components/ApiState";
import { useNearbyTrends } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { formatInterval, toFa } from "@/lib/format";

// Bar scaled to the top item (width), labelled with the item's own percentage.
function MiniBar({ width, label }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${width}%` }} />
      </div>
      <span className="w-12 text-left text-xs font-bold text-foreground">{toFa(label)}٪</span>
    </div>
  );
}

const scopes = [
  { value: "all", label: "همه" },
  { value: "bought", label: "خریده‌اید" },
  { value: "not_bought", label: "هنوز نخریده‌اید — فرصت‌ها" },
];

// Change of the item's share of area orders against the 3 months before.
function ChangeBadge({ item }) {
  if (item.isNew) {
    return <span className="rounded-full bg-violet-50 px-2 py-0.5 text-[11px] font-semibold text-violet-700">جدید در منطقه</span>;
  }
  if (item.growthPercent === null || item.growthPercent === undefined || Math.abs(item.growthPercent) < 10) return null;
  const up = item.growthPercent > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[11px] font-semibold ${up ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-600"}`}>
      <Icon className="h-3 w-3" />
      {toFa(Math.abs(item.growthPercent))}٪ نسبت به ۳ ماه قبل
    </span>
  );
}

// One generic of the area: its share of area orders, buyers, change and your own share.
function TrendRow({ item, rank, data }) {
  return (
    <div className="flex items-center gap-3 rounded-2xl border border-border bg-card p-3 shadow-soft">
      {rank !== undefined && (
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-sm font-semibold text-primary">{toFa(rank)}</span>
      )}
      <ProductImage product={item.product} size={48} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <p className="line-clamp-1 text-sm font-bold text-foreground">{item.product.name}</p>
          <ChangeBadge item={item} />
        </div>
        <p className="text-[11px] text-muted-foreground">
          در {toFa(item.orderPercent)}٪ سفارش‌های منطقه • {toFa(item.buyers)} از {toFa(data.activeNeighborCount)} داروخانه فعال نزدیک در {formatInterval(data.windowDays)} اخیر خریده‌اند
        </p>
        <p className="text-[11px]">
          {item.boughtBySelf ? (
            <span className={item.belowArea ? "text-amber-700" : "text-emerald-700"}>
              شما: در {toFa(item.yourOrderPercent)}٪ سفارش‌های خودتان
              {item.belowArea ? " — کمتر از منطقه" : ""}
            </span>
          ) : (
            <span className="text-primary">شما هنوز این گروه را نخریده‌اید</span>
          )}
        </p>
      </div>
      <div className="w-24 shrink-0">
        <MiniBar width={item.barPercent} label={item.orderPercent} />
      </div>
    </div>
  );
}

export default function NearbyTrends() {
  const { pharmacyId } = usePharmacyId();
  const [scope, setScope] = useState("all");
  const trends = useNearbyTrends(pharmacyId, 15, scope);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-foreground sm:text-2xl">
          <TrendingUp className="h-6 w-6 text-primary" /> روندهای اطراف
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">رفتار خرید داروخانه‌های نزدیک شما — اطلاعات تجمیعی و غیرشخصی</p>
      </div>

      <ApiState query={trends}>
        {(data) => (
          <>
            {/* خلاصه منطقه */}
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><MapPin className="h-5 w-5" /></span>
                <p className="mt-3 text-2xl font-semibold text-foreground">{toFa(data.radiusKm)} کیلومتر</p>
                <p className="text-xs text-muted-foreground">شعاع بررسی</p>
              </div>
              <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><BarChart3 className="h-5 w-5" /></span>
                <p className="mt-3 text-2xl font-semibold text-foreground">{toFa(data.activeNeighborCount)}</p>
                <p className="text-xs text-muted-foreground">
                  داروخانه فعال در {formatInterval(data.windowDays)} اخیر (از {toFa(data.neighborCount)} داروخانه اطراف)
                </p>
              </div>
              <div className="rounded-2xl border border-border bg-card p-4 shadow-soft">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary"><ShieldCheck className="h-5 w-5" /></span>
                <p className="mt-3 text-2xl font-semibold text-foreground">حداقل {toFa(data.minNeighbors)}</p>
                <p className="text-xs text-muted-foreground">داروخانه برای نمایش آمار (حفظ حریم خصوصی)</p>
              </div>
            </div>

            {data.hidden ? (
              <div className="rounded-2xl border border-dashed border-border bg-card/60 p-6 text-center text-sm leading-7 text-muted-foreground">
                در شعاع {toFa(data.radiusKm)} کیلومتری شما {toFa(data.activeNeighborCount)} داروخانه در {formatInterval(data.windowDays)} اخیر خرید داشته‌اند.
                برای اینکه خرید یک داروخانه مشخص قابل شناسایی نباشد، روند منطقه فقط با حداقل {toFa(data.minNeighbors)} داروخانه فعال نمایش داده می‌شود.
              </div>
            ) : (
              <>
                {/* رو به رشد: آنچه سهمش از سفارش‌های منطقه بیشتر شده یا تازه خریده می‌شود */}
                {data.rising.length > 0 && (
                  <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5 shadow-soft">
                    <h3 className="flex items-center gap-2 text-sm font-bold text-foreground">
                      <Sparkles className="h-4 w-4 text-emerald-600" /> رو به رشد در منطقه شما
                    </h3>
                    <p className="mb-3 mt-1 text-xs text-muted-foreground">
                      گروه‌هایی که سهمشان از سفارش‌های داروخانه‌های نزدیک نسبت به {formatInterval(data.windowDays)} قبل بیشتر شده، یا تازه خریده می‌شوند
                    </p>
                    <div className="space-y-2.5">
                      {data.rising.map((t) => <TrendRow key={t.genericId} item={t} data={data} />)}
                    </div>
                  </div>
                )}

                {/* روندهای دسته‌بندی؛ فقط وقتی دسته محصولات در کاتالوگ موجود باشد */}
                {data.categories.length > 0 && (
                  <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
                    <h3 className="text-sm font-bold text-foreground">محبوبیت دسته‌بندی‌ها در منطقه شما</h3>
                    <p className="mt-1 text-xs text-muted-foreground">
                      سهم هر دسته از سفارش‌های داروخانه‌های نزدیک در {formatInterval(data.windowDays)} اخیر
                    </p>
                    <div className="mt-4 space-y-3">
                      {data.categories.map((c) => (
                        <div key={c.name}>
                          <div className="mb-1 flex items-center justify-between text-xs">
                            <span className="text-muted-foreground">{c.name}</span>
                          </div>
                          <MiniBar width={c.barPercent} label={c.orderPercent} />
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* رتبه‌بندی گروه‌های دارویی */}
                <div>
                  <h3 className="text-sm font-bold text-foreground">محبوب‌ترین گروه‌های دارویی در اطراف شما</h3>
                  <p className="mb-3 mt-1 text-xs text-muted-foreground">
                    درصد: سهم هر گروه از سفارش‌های داروخانه‌های نزدیک در {formatInterval(data.windowDays)} اخیر
                  </p>
                  <div className="mb-3 flex flex-wrap gap-2">
                    {scopes.map((s) => (
                      <button
                        key={s.value}
                        onClick={() => setScope(s.value)}
                        className={`rounded-xl px-3.5 py-2 text-sm font-medium transition ${
                          scope === s.value ? "bg-primary text-primary-foreground shadow-soft" : "border border-border bg-card text-muted-foreground hover:bg-accent"
                        }`}
                      >
                        {s.label} ({toFa(data.counts[s.value])})
                      </button>
                    ))}
                  </div>
                  <div className="space-y-2.5">
                    {data.items.length === 0 ? (
                      <p className="rounded-2xl border border-dashed border-border p-4 text-center text-sm text-muted-foreground">موردی در این دسته نیست.</p>
                    ) : (
                      data.items.map((t, idx) => <TrendRow key={t.genericId} item={t} rank={idx + 1} data={data} />)
                    )}
                  </div>
                </div>
              </>
            )}
          </>
        )}
      </ApiState>
    </div>
  );
}
