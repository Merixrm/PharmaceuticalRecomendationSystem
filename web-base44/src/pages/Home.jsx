import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Search, ShieldCheck, MapPin, Truck, HeartPulse, ChevronLeft, Tag, Users, Package } from "lucide-react";
import { Image } from "@/components/ui/image";
import SectionHeader from "@/components/SectionHeader";
import ProductCard from "@/components/ProductCard";
import CategoryCard from "@/components/public/CategoryCard";
import PharmacyCard from "@/components/public/PharmacyCard";
import {
  categories,
  products,
  popularProducts,
  pharmacies,
  campaigns,
  toFa,
} from "@/data/demoData";
import { HERO_IMAGE } from "@/data/assets";

const features = [
  { icon: ShieldCheck, title: "محصولات اصل", desc: "تضمین اصالت و کیفیت" },
  { icon: MapPin, title: "داروخانه نزدیک", desc: "ارسال از نزدیک‌ترین شعبه" },
  { icon: Truck, title: "ارسال سریع", desc: "تحویل در کوتاه‌ترین زمان" },
  { icon: HeartPulse, title: "پشتیبانی سلامت", desc: "مشاوره دارویی رایگان" },
];

const utilityCards = [
  { icon: MapPin, title: "داروخانه‌های نزدیک", desc: "نزدیک‌ترین داروخانه‌های معتبر را پیدا کنید", cta: "مشاهده داروخانه‌ها", to: "/pharmacies", color: "#0d9488" },
  { icon: Package, title: "خریدهای پرتکرار باهم", desc: "پکیج‌های دارویی پرطرفدار و اقتصادی", cta: "مشاهده پکیج‌ها", to: "/products", color: "#2563eb" },
  { icon: Tag, title: "پیشنهادها و تخفیف‌ها", desc: "بهترین تخفیف‌های این هفته", cta: "مشاهده تخفیف‌ها", to: "/products", color: "#e11d48" },
];

export default function Home() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const recommended = products.slice(10, 16);
  const recentlyViewed = products.slice(4, 8);

  const submit = (e) => {
    e.preventDefault();
    navigate(`/products?q=${encodeURIComponent(query)}`);
  };

  return (
    <div>
      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-bl from-accent/60 via-background to-background">
        <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 sm:px-6 lg:grid-cols-2 lg:py-16 lg:px-8">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
              <HeartPulse className="h-3.5 w-3.5" /> پلتفرم هوشمند دارو
            </span>
            <h1 className="mt-4 text-3xl font-extrabold leading-tight text-foreground text-balance sm:text-4xl lg:text-5xl">
              سلامت شما، <span className="text-primary">اولویت ماست</span>
            </h1>
            <p className="mt-4 max-w-md text-sm leading-7 text-muted-foreground sm:text-base">
              جستجوی دارو، مقایسه برندها و خرید هوشمند از داروخانه‌های معتبر. پیشنهادهای ما بر اساس نیاز شما و رفتار خرید داروخانه‌های اطراف تنظیم می‌شود.
            </p>
            <form onSubmit={submit} className="mt-6 flex max-w-md items-center rounded-2xl border border-input bg-card p-1.5 shadow-soft">
              <button type="submit" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground">
                <Search className="h-5 w-5" />
              </button>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="جستجوی دارو، محصول یا دسته‌بندی..."
                className="w-full bg-transparent px-3 text-sm outline-none placeholder:text-muted-foreground"
              />
            </form>
            <div className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {features.map((f) => {
                const Icon = f.icon;
                return (
                  <div key={f.title} className="flex items-center gap-2.5 rounded-xl bg-card/70 p-2.5 shadow-soft">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <Icon className="h-5 w-5" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-xs font-bold text-foreground">{f.title}</p>
                      <p className="truncate text-[11px] text-muted-foreground">{f.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="relative hidden lg:block animate-fade-in">
            <div className="overflow-hidden rounded-3xl bg-accent/50 p-2 shadow-card">
              <Image
                src={HERO_IMAGE}
                fittingType="fit"
                className="aspect-square w-full rounded-2xl"
                alt="داروخانه"
              />
            </div>
            <div className="absolute -bottom-4 right-4 w-56 rounded-2xl border border-border bg-card p-3 shadow-pop">
              <p className="text-xs font-bold text-foreground">جامعه‌ای سالم‌تر، فردا قوی‌تر</p>
              <ul className="mt-2 space-y-1 text-[11px] text-muted-foreground">
                <li className="flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-primary" /> ارسال سریع دارو</li>
                <li className="flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-primary" /> پشتیبانی ۲۴ ساعته</li>
                <li className="flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-primary" /> پیشنهاد هوشمند</li>
              </ul>
              <div className="mt-2.5 inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-bold text-primary">
                <Users className="h-3 w-3" /> +۱۰٬۰۰۰ کاربر
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* دسته‌بندی‌ها */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <SectionHeader title="جستجو بر اساس دسته‌بندی" subtitle="پربازدیدترین دسته‌های دارویی" to="/categories" />
        <div className="grid grid-cols-3 gap-3 sm:grid-cols-5 lg:grid-cols-10">
          {categories.map((c) => (
            <CategoryCard key={c.id} category={c} to={`/products?cat=${c.id}`} />
          ))}
        </div>
      </section>

      {/* پیشنهاد ویژه برای شما */}
      <section className="mx-auto max-w-7xl px-4 pb-2 sm:px-6 lg:px-8">
        <SectionHeader title="پیشنهاد ویژه برای شما" subtitle="بر اساس پربازدیدترین محصولات" to="/products" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {recommended.slice(0, 4).map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      {/* کمپین‌ها */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <SectionHeader title="پیشنهادها و تخفیف‌ها" subtitle="بهترین فرصت‌های خرید این هفته" />
        <div className="grid gap-4 md:grid-cols-3">
          {campaigns.map((c) => (
            <div
              key={c.id}
              className="relative overflow-hidden rounded-2xl p-5 shadow-soft transition hover:shadow-card"
              style={{ background: `linear-gradient(135deg, ${c.color}1a, ${c.color}08)` }}
            >
              <span className="rounded-full px-2.5 py-1 text-xs font-bold text-white" style={{ background: c.color }}>
                {c.tag}
              </span>
              <h3 className="mt-3 text-base font-extrabold text-foreground">{c.title}</h3>
              <p className="mt-1 text-sm text-muted-foreground">{c.subtitle}</p>
              <div className="mt-4 flex items-center gap-1 text-sm font-bold" style={{ color: c.color }}>
                مشاهده و خرید <ChevronLeft className="h-4 w-4" />
              </div>
              <div
                className="absolute -bottom-6 -left-6 h-24 w-24 rounded-full opacity-10"
                style={{ background: c.color }}
              />
            </div>
          ))}
        </div>
      </section>

      {/* محصولات محبوب */}
      <section className="mx-auto max-w-7xl px-4 pb-2 sm:px-6 lg:px-8">
        <SectionHeader title="محصولات محبوب" subtitle="پرطرفدارترین داروها و مکمل‌ها" to="/products" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {popularProducts.slice(0, 8).map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      {/* کارت‌های ابزاری */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid gap-4 md:grid-cols-3">
          {utilityCards.map((u) => {
            const Icon = u.icon;
            return (
              <div key={u.title} className="flex flex-col rounded-2xl border border-border bg-card p-5 shadow-soft">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl" style={{ background: `${u.color}1a`, color: u.color }}>
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-3 text-sm font-bold text-foreground">{u.title}</h3>
                <p className="mt-1 flex-1 text-xs leading-6 text-muted-foreground">{u.desc}</p>
                <a href={u.to} className="mt-3 flex items-center gap-1 text-sm font-bold text-primary">
                  {u.cta} <ChevronLeft className="h-4 w-4" />
                </a>
              </div>
            );
          })}
        </div>
      </section>

      {/* مشاهده‌شده اخیر */}
      <section className="mx-auto max-w-7xl px-4 pb-2 sm:px-6 lg:px-8">
        <SectionHeader title="محصولات مشاهده‌شده اخیر" subtitle="ادامه جستجوی قبلی شما" to="/products" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {recentlyViewed.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      {/* داروخانه‌های پیشنهادی */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <SectionHeader title="داروخانه‌های پیشنهادی" subtitle="داروخانه‌های معتبر و بررسی‌شده" to="/pharmacies" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {pharmacies.slice(0, 6).map((p) => (
            <PharmacyCard key={p.id} pharmacy={p} />
          ))}
        </div>
      </section>
    </div>
  );
}