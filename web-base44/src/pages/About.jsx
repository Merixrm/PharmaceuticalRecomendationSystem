import React from "react";
import { ShieldCheck, Truck, HeartPulse, Users, Award, Headphones } from "lucide-react";
import { Image } from "@/components/ui/image";
import { HERO_IMAGE } from "@/data/assets";

const values = [
  { icon: ShieldCheck, title: "اصالت و کیفیت", desc: "تمام محصولات با تأییدیه اصالت عرضه می‌شوند." },
  { icon: HeartPulse, title: "تمرکز بر سلامت", desc: "پیشنهادهای ما بر اساس نیاز واقعی کاربران طراحی شده‌اند." },
  { icon: Truck, title: "ارسال سریع", desc: "از نزدیک‌ترین داروخانه به شما ارسال می‌شود." },
  { icon: Headphones, title: "پشتیبانی", desc: "مشاوران دارویی ما همیشه پاسخگوی شما هستند." },
];

const stats = [
  { value: "+۱۰٬۰۰۰", label: "کاربر فعال" },
  { value: "+۵۰۰", label: "داروخانه عضو" },
  { value: "+۸۰", label: "برند دارویی" },
  { value: "۹۸٪", label: "رضایت مشتری" },
];

export default function About() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <section className="grid items-center gap-8 lg:grid-cols-2">
        <div>
          <h1 className="text-3xl font-extrabold text-foreground text-balance">درباره داروپلاس</h1>
          <p className="mt-4 text-sm leading-7 text-muted-foreground">
            داروپلاس پلتفرمی هوشمند برای پیشنهاد و فروش محصولات دارویی است. ما با تحلیل رفتار خرید داروخانه‌ها، الگوهای خرید پرتکرار و محبوبیت محلی، بهترین محصولات را به‌صورت ساده و قابل‌فهم به شما پیشنهاد می‌دهیم.
          </p>
          <p className="mt-3 text-sm leading-7 text-muted-foreground">
            هدف ما ساده‌سازی تصمیم‌گیری خرید برای داروخانه‌ها و دسترسی آسان مصرف‌کنندگان به داروهای اصل است.
          </p>
        </div>
        <div className="overflow-hidden rounded-3xl bg-accent/50 p-2 shadow-card">
          <Image src={HERO_IMAGE} fittingType="fit" className="aspect-[4/3] w-full rounded-2xl" alt="داروپلاس" />
        </div>
      </section>

      <section className="mt-14 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {stats.map((s) => (
          <div key={s.label} className="rounded-2xl border border-border bg-card p-5 text-center shadow-soft">
            <p className="text-2xl font-extrabold text-primary">{s.value}</p>
            <p className="mt-1 text-xs text-muted-foreground">{s.label}</p>
          </div>
        ))}
      </section>

      <section className="mt-14">
        <h2 className="text-xl font-extrabold text-foreground">ارزش‌های ما</h2>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {values.map((v) => {
            const Icon = v.icon;
            return (
              <div key={v.title} className="rounded-2xl border border-border bg-card p-5 shadow-soft">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-3 text-sm font-bold text-foreground">{v.title}</h3>
                <p className="mt-1 text-xs leading-6 text-muted-foreground">{v.desc}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}