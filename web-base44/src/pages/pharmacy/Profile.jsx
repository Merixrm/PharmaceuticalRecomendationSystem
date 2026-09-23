import React from "react";
import { User, MapPin, Phone, Mail, Building2, ShieldCheck, Bell } from "lucide-react";
import { toFa } from "@/data/demoData";

const fields = [
  { icon: Building2, label: "نام داروخانه", value: "داروخانه دکتر مهدی" },
  { icon: MapPin, label: "آدرس", value: "تهران، خیابان ولیعصر، پلاک ۱۲۳" },
  { icon: Phone, label: "تلفن", value: "۰۲۱-۱۲۳۴۵۶۷۸" },
  { icon: Mail, label: "ایمیل", value: "mehdi@darouplus.ir" },
];

export default function Profile() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-foreground sm:text-2xl">پروفایل داروخانه</h1>
        <p className="mt-1 text-sm text-muted-foreground">اطلاعات حساب و تنظیمات داروخانه شما</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-border bg-card p-5 text-center shadow-soft">
          <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-primary text-3xl font-semibold text-primary-foreground">م</div>
          <h2 className="mt-4 text-base font-semibold text-foreground">داروخانه دکتر مهدی</h2>
          <p className="mt-1 flex items-center justify-center gap-1 text-xs text-muted-foreground">
            <ShieldCheck className="h-4 w-4 text-primary" /> داروخانه تأییدشده
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2 border-t border-border pt-4 text-center">
            <div>
              <p className="text-lg font-semibold text-primary">{toFa(1240)}</p>
              <p className="text-[11px] text-muted-foreground">سفارش کل</p>
            </div>
            <div>
              <p className="text-lg font-semibold text-primary">{toFa(4.8)}</p>
              <p className="text-[11px] text-muted-foreground">امتیاز</p>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2">
          <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
            <h3 className="mb-4 text-sm font-bold text-foreground">اطلاعات داروخانه</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              {fields.map((f) => {
                const Icon = f.icon;
                return (
                  <div key={f.label} className="rounded-xl bg-muted/40 p-3">
                    <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground"><Icon className="h-3.5 w-3.5" /> {f.label}</p>
                    <p className="mt-1 text-sm font-bold text-foreground">{f.value}</p>
                  </div>
                );
              })}
            </div>
            <button className="mt-4 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-primary-foreground transition hover:opacity-90">ویرایش اطلاعات</button>
          </div>

          <div className="mt-4 rounded-2xl border border-border bg-card p-5 shadow-soft">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-foreground"><Bell className="h-4 w-4 text-primary" /> تنظیمات اعلان</h3>
            {[
              { label: "یادآوری سفارش مجدد", on: true },
              { label: "پیشنهادهای جدید", on: true },
              { label: "روندهای اطراف", on: false },
              { label: "تخفیف‌ها و کمپین‌ها", on: true },
            ].map((s) => (
              <div key={s.label} className="flex items-center justify-between border-b border-border py-2.5 last:border-0">
                <span className="text-sm text-foreground">{s.label}</span>
                <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${s.on ? "bg-emerald-50 text-emerald-600" : "bg-muted text-muted-foreground"}`}>
                  {s.on ? "فعال" : "غیرفعال"}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}