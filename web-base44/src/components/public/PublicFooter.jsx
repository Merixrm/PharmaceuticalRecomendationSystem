import React from "react";
import { Link } from "react-router-dom";
import { MapPin, Phone, Mail, Instagram, Send } from "lucide-react";
import Logo from "@/components/Logo";

const cols = [
  {
    title: "پلتفرم",
    links: [
      { label: "خانه", to: "/" },
      { label: "محصولات", to: "/products" },
      { label: "دسته‌بندی‌ها", to: "/categories" },
      { label: "داروخانه‌ها", to: "/pharmacies" },
    ],
  },
  {
    title: "داروخانه‌ها",
    links: [
      { label: "داشبورد داروخانه", to: "/pharmacy/dashboard" },
      { label: "پیشنهادها", to: "/pharmacy/suggestions" },
      { label: "سفارش جدید", to: "/pharmacy/new-order" },
      { label: "یادآوری سفارش مجدد", to: "/pharmacy/reorder" },
    ],
  },
  {
    title: "شرکت",
    links: [
      { label: "درباره ما", to: "/about" },
      { label: "تماس با ما", to: "/about" },
      { label: "سوالات متداول", to: "/about" },
      { label: "حریم خصوصی", to: "/about" },
    ],
  },
];

export default function PublicFooter() {
  return (
    <footer className="mt-16 border-t border-border bg-card">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <Logo />
            <p className="mt-4 max-w-sm text-sm leading-7 text-muted-foreground">
              داروپلاس پلتفرم هوشمند پیشنهاد محصولات دارویی برای داروخانه‌هاست. ما با تحلیل رفتار خرید، محصولات مرتبط را به‌صورت ساده و قابل‌فهم پیشنهاد می‌دهیم.
            </p>
            <div className="mt-5 flex items-center gap-2">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent text-primary"><Instagram className="h-4 w-4" /></span>
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent text-primary"><Send className="h-4 w-4" /></span>
            </div>
          </div>
          {cols.map((c) => (
            <div key={c.title}>
              <h4 className="text-sm font-bold text-foreground">{c.title}</h4>
              <ul className="mt-4 space-y-2.5">
                {c.links.map((l) => (
                  <li key={l.label}>
                    <Link to={l.to} className="text-sm text-muted-foreground transition hover:text-primary">
                      {l.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-10 flex flex-col items-center justify-between gap-4 border-t border-border pt-6 sm:flex-row">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-muted-foreground">
            <span className="flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5" /> تهران، خیابان ولیعصر</span>
            <span className="flex items-center gap-1.5"><Phone className="h-3.5 w-3.5" /> ۰۲۱-۱۲۳۴۵۶۷۸</span>
            <span className="flex items-center gap-1.5"><Mail className="h-3.5 w-3.5" /> info@darouplus.ir</span>
          </div>
          <p className="text-xs text-muted-foreground">© ۱۴۰۳ داروپلاس — تمامی حقوق محفوظ است.</p>
        </div>
      </div>
    </footer>
  );
}