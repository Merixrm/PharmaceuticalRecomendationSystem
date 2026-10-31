import React from "react";
import { X } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import { reasonDetails, suggestionLevels } from "@/lib/recommendation-labels";
import { formatPrice, toFa } from "@/lib/format";

// Each reason's share of the suggestion's score, as returned by the API
// (reasonDetails: [{ code, text, percent }], most important first).
function ReasonBar({ text, percent }) {
  return (
    <li className="rounded-xl bg-accent/40 px-3 py-2">
      <p className="text-xs leading-6 text-accent-foreground">{text}</p>
      <div className="mt-1.5 flex items-center gap-2">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
          <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${percent}%` }} />
        </div>
        <span className="text-[11px] font-bold text-foreground">{toFa(percent)}٪</span>
      </div>
    </li>
  );
}

export default function SuggestionDetailModal({ suggestion, onClose }) {
  if (!suggestion) return null;
  const { product } = suggestion;
  const level = suggestionLevels[suggestion.level] || suggestionLevels.recommended;
  const details = suggestion.reasonDetails
    ?? suggestion.reasons.filter((key) => reasonDetails[key]).map((key) => ({ code: key, text: reasonDetails[key], percent: null }));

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
            {product.generic && <p className="text-xs text-muted-foreground">{product.generic}</p>}
            <p className="mt-1 text-sm font-semibold text-primary">{formatPrice(product.price)}</p>
          </div>
        </div>

        <div className="mt-4">
          <h5 className="mb-2 text-sm font-bold text-foreground">دلیل‌های پیشنهاد</h5>
          <ul className="space-y-2">
            {details.map((d) => (
              d.percent === null
                ? <li key={d.code} className="rounded-xl bg-accent/40 px-3 py-2 text-xs leading-6 text-accent-foreground">{d.text}</li>
                : <ReasonBar key={d.code} text={d.text} percent={d.percent} />
            ))}
          </ul>
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
            درصدها سهم هر دلیل در امتیاز این پیشنهاد است. مدل از سابقه خرید شما، داروخانه‌های با الگوی خرید مشابه،
            داروخانه‌های نزدیک، محبوبیت کلی و فصل یاد می‌گیرد و دلیل‌ها همان عواملی هستند که بیشترین اثر را داشته‌اند.
          </p>
        </div>
      </div>
    </div>
  );
}
