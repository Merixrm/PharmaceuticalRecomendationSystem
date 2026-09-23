import React from "react";
import { X, Check } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import { getProduct, suggestionReasons, suggestionLevels, formatPrice, toFa } from "@/data/demoData";

const factorLabels = {
  you: "ترجیح شما",
  recent: "ترجیح اخیر",
  local: "محبوبیت محلی",
  overall: "محبوبیت کلی",
};

function FactorBar({ label, value, color }) {
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="text-muted-foreground">{label}</span>
        <span className="font-bold text-foreground">{toFa(value)}٪</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${value}%`, background: color }} />
      </div>
    </div>
  );
}

export default function SuggestionDetailModal({ suggestion, onClose }) {
  if (!suggestion) return null;
  const product = getProduct(suggestion.productId);
  if (!product) return null;
  const level = suggestionLevels[suggestion.level];

  const detailPoints = [
    { key: "frequentBuy", text: "شما قبلاً این داروی ژنریک را خریداری کرده‌اید" },
    { key: "nearbyPopular", text: "داروخانه‌های مشابه این محصول را می‌خرند" },
    { key: "popular", text: "این محصول در منطقه شما محبوب است" },
    { key: "recent", text: "خریدهای اخیر شما نشان‌دهنده تمایل به این برند است" },
    { key: "cartTogether", text: "این محصول معمولاً همراه سفارش فعلی شما خریداری می‌شود" },
    { key: "trending", text: "این محصول در حال حاضر ترند منطقه شماست" },
  ].filter((d) => suggestion.reasons.includes(d.key));

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center" role="dialog">
      <div className="absolute inset-0 bg-black/40 backdrop-blur-sm animate-fade-in" onClick={onClose} />
      <div className="relative z-10 max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-3xl bg-card p-5 shadow-pop animate-scale-in sm:rounded-3xl scrollbar-thin">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <span className="rounded-full px-2.5 py-0.5 text-[11px] font-bold" style={{ background: level.bg, color: level.color }}>
              {level.label}
            </span>
            <h3 className="mt-2 text-lg font-semibold text-foreground">چرا این محصول؟</h3>
          </div>
          <button onClick={onClose} className="flex h-9 w-9 items-center justify-center rounded-xl border border-border text-muted-foreground transition hover:bg-accent">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex gap-3 rounded-2xl bg-muted/40 p-3">
          <ProductImage product={product} size={72} />
          <div className="flex flex-col justify-center">
            <h4 className="text-sm font-bold text-foreground">{product.name}</h4>
            <p className="text-xs text-muted-foreground">{product.generic}</p>
            <p className="mt-1 text-sm font-semibold text-primary">{formatPrice(product.price)}</p>
          </div>
        </div>

        <div className="mt-4">
          <h5 className="mb-2 text-sm font-bold text-foreground">دلیل‌های پیشنهاد</h5>
          <ul className="space-y-2">
            {detailPoints.map((d) => (
              <li key={d.key} className="flex items-start gap-2 rounded-xl bg-accent/40 px-3 py-2 text-xs leading-6 text-accent-foreground">
                <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                {d.text}
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-5">
          <h5 className="mb-3 text-sm font-bold text-foreground">فاکتورهای تأثیرگذار</h5>
          <div className="space-y-3">
            <FactorBar label={factorLabels.you} value={suggestion.factors.you} color="#0d9488" />
            <FactorBar label={factorLabels.recent} value={suggestion.factors.recent} color="#2563eb" />
            <FactorBar label={factorLabels.local} value={suggestion.factors.local} color="#9333ea" />
            <FactorBar label={factorLabels.overall} value={suggestion.factors.overall} color="#ea580c" />
          </div>
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
            این پیشنهاد بر اساس ترکیب سابقه خرید شما، رفتار داروخانه‌های مشابه و محبوبیت منطقه تولید شده است. شماره‌ها فقط برای نمایش میزان ارتباط هستند.
          </p>
        </div>
      </div>
    </div>
  );
}