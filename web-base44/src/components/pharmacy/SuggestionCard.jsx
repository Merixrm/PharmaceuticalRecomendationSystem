import React, { useState } from "react";
import { ChevronDown, Plus, Check, Info } from "lucide-react";
import { cn } from "@/lib/utils";
import ProductImage from "@/components/ProductImage";
import QuantitySelector from "@/components/QuantitySelector";
import { suggestionReasons, suggestionLevels } from "@/lib/recommendation-labels";
import { formatPrice, toFa } from "@/lib/format";
import { useCart } from "@/lib/cart-context";
import { logEvent } from "@/lib/feedback";
import { usePharmacyId } from "@/lib/pharmacy-context";
import VoteButtons from "@/components/pharmacy/VoteButtons";

// Stock line; nothing is shown when the catalog has no stock figure.
export function StockLabel({ stock }) {
  if (stock === null || stock === undefined) return null;
  return stock > 0 ? (
    <span className="text-[11px] font-medium text-emerald-600">موجود ({toFa(stock)} عدد)</span>
  ) : (
    <span className="text-[11px] font-medium text-rose-500">ناموجود</span>
  );
}

// page names the page the card is on, for the feedback log.
export default function SuggestionCard({ suggestion, onShowDetails, compact = false, page = "suggestions" }) {
  const [qty, setQty] = useState(1);
  const [open, setOpen] = useState(false);
  const cart = useCart();
  const { pharmacyId } = usePharmacyId();
  const { product } = suggestion;
  const level = suggestionLevels[suggestion.level] || suggestionLevels.recommended;
  const inCart = cart.items.some((i) => i.productId === product.id);

  const handleAdd = () => {
    cart.addItem(product, qty);
    logEvent(pharmacyId, suggestion, "add_to_cart", page);
  };
  const showDetails = () => {
    logEvent(pharmacyId, suggestion, "click", page);
    onShowDetails?.(suggestion);
  };

  return (
    <div className="flex flex-col rounded-2xl border border-border bg-card p-4 shadow-soft transition hover:shadow-card">
      <div className="flex gap-4">
        <div className="shrink-0">
          <ProductImage product={product} size={88} />
        </div>
        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-start justify-between gap-2">
            <span
              className="rounded-full px-2.5 py-0.5 text-[11px] font-bold"
              style={{ background: level.bg, color: level.color }}
            >
              {level.label}
            </span>
            <div className="flex items-center gap-1">
              <VoteButtons suggestion={suggestion} page={page} size="sm" />
              <button
                onClick={showDetails}
                className="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition hover:bg-accent hover:text-primary"
                aria-label="چرا پیشنهاد شده؟"
              >
                <Info className="h-4 w-4" />
              </button>
            </div>
          </div>
          <h3 className="mt-1.5 line-clamp-1 text-sm font-bold text-foreground">{product.name}</h3>
          {product.generic && <p className="mt-0.5 text-xs text-muted-foreground">{product.generic}</p>}
          {product.brand && <p className="mt-0.5 text-xs text-muted-foreground">برند: {product.brand}</p>}
          <div className="mt-2 flex items-center justify-between">
            <span className="text-sm font-semibold text-primary">{formatPrice(product.price)}</span>
            <StockLabel stock={product.stock} />
          </div>
        </div>
      </div>

      {!compact && (
        <>
          <div className="mt-3 rounded-xl bg-accent/50 px-3 py-2">
            <p className="text-xs leading-6 text-accent-foreground">
              {suggestion.reasonTexts?.[0] ?? suggestionReasons[suggestion.reasons[0]]}
            </p>
          </div>

          <button
            onClick={() => {
              if (!open) logEvent(pharmacyId, suggestion, "click", page);
              setOpen((v) => !v);
            }}
            className="mt-2 flex items-center justify-between rounded-xl px-2 py-1.5 text-xs font-semibold text-muted-foreground transition hover:text-primary"
          >
            چرا این محصول پیشنهاد شده؟
            <ChevronDown className={cn("h-4 w-4 transition-transform", open && "rotate-180")} />
          </button>
          {open && (
            <ul className="mt-1 space-y-1.5 animate-fade-in">
              {(suggestion.reasonTexts ?? suggestion.reasons.map((r) => suggestionReasons[r])).map((text) => (
                <li key={text} className="flex items-start gap-2 text-xs leading-5 text-muted-foreground">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
                  {text}
                </li>
              ))}
            </ul>
          )}

          <div className="mt-3 flex items-center gap-2">
            <QuantitySelector value={qty} onChange={setQty} size="sm" min={1} max={product.stock || 999} />
            <button
              onClick={handleAdd}
              className={cn(
                "flex flex-1 items-center justify-center gap-1.5 rounded-xl py-2.5 text-sm font-bold transition",
                inCart ? "bg-emerald-50 text-emerald-700" : "bg-primary text-primary-foreground hover:opacity-90"
              )}
            >
              {inCart ? <Check className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
              {inCart ? "به سفارش اضافه شد" : "افزودن به سفارش"}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
