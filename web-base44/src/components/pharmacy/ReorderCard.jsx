import React, { useState } from "react";
import { RotateCw, Clock, Calendar, Check, AlertCircle, Replace } from "lucide-react";
import { cn } from "@/lib/utils";
import ProductImage from "@/components/ProductImage";
import QuantitySelector from "@/components/QuantitySelector";
import { formatDate, formatInterval, formatPrice, toFa } from "@/lib/format";
import { useCart } from "@/lib/cart-context";
import { logEvent } from "@/lib/feedback";
import { usePharmacyId } from "@/lib/pharmacy-context";
import VoteButtons from "@/components/pharmacy/VoteButtons";

// A due reorder reminder from the API (type "reorder").
export default function ReorderCard({ reminder, page = "reorder" }) {
  const [qty, setQty] = useState(1);
  const cart = useCart();
  const { pharmacyId } = usePharmacyId();
  const { product } = reminder;
  const inCart = cart.items.some((i) => i.productId === product.id);
  const overdue = reminder.overdueDays > 0;
  // A product that is not due yet (due within the next two weeks).
  const soon = reminder.daysUntilDue > 0;
  const note = soon
    ? `حدوداً ${toFa(reminder.daysUntilDue)} روز دیگر زمان سفارش این محصول است`
    : overdue
    ? `زمان سفارش مجدد این قلم ${toFa(reminder.overdueDays)} روز پیش بوده است`
    : formatInterval(reminder.intervalDays)
      ? `این محصول را معمولاً هر ${formatInterval(reminder.intervalDays)} یک‌بار سفارش می‌دهید`
      : "به احتمال زیاد این قلم را در یک ماه آینده دوباره سفارش می‌دهید";

  return (
    <div className={cn("rounded-2xl border bg-card p-4 shadow-soft transition hover:shadow-card", overdue ? "border-amber-200" : "border-border")}>
      <div className="flex gap-4">
        <div className="shrink-0">
          <ProductImage product={product} size={80} />
        </div>
        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-center gap-1.5">
            <span className="ms-auto order-last"><VoteButtons suggestion={reminder} page={page} size="sm" /></span>
            <RotateCw className={cn("h-4 w-4", overdue ? "text-amber-500" : "text-primary")} />
            <span className={cn("text-xs font-bold", overdue ? "text-amber-600" : "text-primary")}>
              {soon ? `${toFa(reminder.daysUntilDue)} روز دیگر` : overdue ? `${toFa(reminder.overdueDays)} روز تأخیر` : "زمان سفارش مجدد"}
            </span>
          </div>
          <h3 className="mt-1.5 line-clamp-1 text-sm font-bold text-foreground">{product.name}</h3>
          {product.generic && <p className="mt-0.5 text-xs text-muted-foreground">{product.generic}</p>}
          <span className="mt-1 text-sm font-semibold text-primary">{formatPrice(product.price)}</span>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div className="rounded-lg bg-muted/50 px-2.5 py-2">
          <span className="flex items-center gap-1 text-muted-foreground"><Calendar className="h-3.5 w-3.5" /> آخرین خرید</span>
          <span className="mt-1 block font-semibold text-foreground">{formatDate(reminder.lastPurchaseDate)}</span>
        </div>
        <div className="rounded-lg bg-muted/50 px-2.5 py-2">
          <span className="flex items-center gap-1 text-muted-foreground"><Clock className="h-3.5 w-3.5" /> موعد سفارش</span>
          <span className="mt-1 block font-semibold text-foreground">{formatDate(reminder.dueDate)}</span>
        </div>
      </div>

      {reminder.usualProduct && (
        <div className="mt-2.5 flex items-start gap-2 rounded-lg bg-sky-50 px-2.5 py-2 text-xs leading-6 text-sky-800">
          <Replace className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            برند همیشگی شما موجود نیست، این جایگزین است.
            <span className="block text-sky-700/80">برند همیشگی: {reminder.usualProduct.name}</span>
          </span>
        </div>
      )}

      <div className={cn("mt-2.5 flex items-start gap-2 rounded-lg px-2.5 py-2 text-xs leading-6", overdue ? "bg-amber-50 text-amber-700" : "bg-accent/50 text-accent-foreground")}>
        {overdue ? <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> : <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0" />}
        {note}
      </div>

      <div className="mt-3 flex items-center gap-2">
        <QuantitySelector value={qty} onChange={setQty} size="sm" min={1} max={product.stock || 999} />
        <button
          onClick={() => {
            cart.addItem(product, qty);
            logEvent(pharmacyId, reminder, "add_to_cart", page);
          }}
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-xl py-2.5 text-sm font-bold transition",
            inCart ? "bg-emerald-50 text-emerald-700" : "bg-primary text-primary-foreground hover:opacity-90"
          )}
        >
          {inCart ? <Check className="h-4 w-4" /> : <RotateCw className="h-4 w-4" />}
          {inCart ? "اضافه شد" : "سفارش مجدد"}
        </button>
      </div>
    </div>
  );
}
