import React, { useState } from "react";
import { MapPin, Building2, CalendarDays, Users, ShoppingBag, Database, Phone, Warehouse } from "lucide-react";
import ApiState from "@/components/ApiState";
import PharmacySwitcher from "@/components/pharmacy/PharmacySwitcher";
import { useMeta, usePharmacy } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { faDigits, formatDate, toFa } from "@/lib/format";

function Field({ icon: Icon, label, value, ltr = false }) {
  return (
    <div className="rounded-xl bg-muted/40 p-3">
      <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground"><Icon className="h-3.5 w-3.5" /> {label}</p>
      <p className="mt-1 text-sm font-bold text-foreground" dir={ltr ? "ltr" : undefined}>{value}</p>
    </div>
  );
}

export default function Profile() {
  const { pharmacyId } = usePharmacyId();
  const pharmacy = usePharmacy(pharmacyId);
  const meta = useMeta();
  const [switcherOpen, setSwitcherOpen] = useState(false);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-foreground sm:text-2xl">پروفایل داروخانه</h1>
        <p className="mt-1 text-sm text-muted-foreground">اطلاعات داروخانه از سیستم فروش</p>
      </div>

      <ApiState query={pharmacy}>
        {(p) => (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="rounded-2xl border border-border bg-card p-5 text-center shadow-soft">
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-primary text-3xl font-semibold text-primary-foreground">د</div>
              <h2 className="mt-4 text-base font-semibold text-foreground">{p.name}</h2>
              {(p.town || p.province) && (
                <p className="mt-1 text-xs text-muted-foreground">{[p.town, p.province].filter(Boolean).join("، ")}</p>
              )}
              <p className="mt-1 text-xs text-muted-foreground">
                {p.hasTrainingHistory ? "دارای سابقه خرید در داده آموزش مدل" : "بدون سابقه در داده آموزش؛ پیشنهادها عمومی‌ترند"}
              </p>
              <div className="mt-4 grid grid-cols-2 gap-2 border-t border-border pt-4 text-center">
                <div>
                  <p className="text-lg font-semibold text-primary">{toFa(p.orderCount)}</p>
                  <p className="text-[11px] text-muted-foreground">سفارش</p>
                </div>
                <div>
                  <p className="text-lg font-semibold text-primary">{toFa(p.productCount)}</p>
                  <p className="text-[11px] text-muted-foreground">محصول متمایز</p>
                </div>
              </div>
              <button onClick={() => setSwitcherOpen(true)} className="mt-4 w-full rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-primary-foreground transition hover:opacity-90">
                تغییر داروخانه
              </button>
            </div>

            <div className="space-y-4 lg:col-span-2">
              <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
                <h3 className="mb-4 text-sm font-bold text-foreground">اطلاعات داروخانه</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field icon={Building2} label="کد مشتری" value={faDigits(p.id)} />
                  <Field icon={Phone} label="تلفن" ltr value={faDigits([p.phone, p.mobile].filter(Boolean).join(" / ")) || "ثبت نشده"} />
                  <div className="sm:col-span-2">
                    <Field icon={MapPin} label="آدرس" value={p.address || "ثبت نشده"} />
                  </div>
                  <Field icon={Warehouse} label="انبار تأمین‌کننده" value={p.warehouseTitle || "نامشخص"} />
                  <Field
                    icon={MapPin}
                    label="موقعیت جغرافیایی"
                    ltr
                    value={p.latitude !== null ? `${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}` : "ثبت نشده"}
                  />
                  <Field icon={Users} label="داروخانه‌های شعاع ۱ کیلومتری" value={toFa(p.neighborCount)} />
                  <Field icon={ShoppingBag} label="اولین خرید" value={formatDate(p.firstPurchaseDate)} />
                  <Field icon={CalendarDays} label="آخرین خرید" value={formatDate(p.lastPurchaseDate)} />
                </div>
              </div>

              {meta.data && (
                <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
                  <h3 className="mb-4 flex items-center gap-2 text-sm font-bold text-foreground"><Database className="h-4 w-4 text-primary" /> مدل پیشنهاد</h3>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field icon={CalendarDays} label="بازه داده فروش" value={`${formatDate(meta.data.dataStartDate)} تا ${formatDate(meta.data.dataEndDate)}`} />
                    <Field icon={CalendarDays} label="پایان داده آموزش" value={formatDate(meta.data.referenceDate)} />
                    <Field icon={Users} label="داروخانه‌ها" value={toFa(meta.data.pharmacyCount)} />
                    <Field icon={ShoppingBag} label="محصولات / گروه‌های ژنریک" value={`${toFa(meta.data.productCount)} / ${toFa(meta.data.genericCount)}`} />
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </ApiState>

      {switcherOpen && <PharmacySwitcher onClose={() => setSwitcherOpen(false)} />}
    </div>
  );
}
