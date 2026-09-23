import React from "react";
import { Link } from "react-router-dom";
import { Trash2, ShoppingCart, ArrowLeft, Check } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import QuantitySelector from "@/components/QuantitySelector";
import { getProduct, formatPrice, toFa } from "@/data/demoData";
import { useCart } from "@/lib/cart-context";

export default function Cart() {
  const cart = useCart();
  const items = cart.items.map((i) => ({ ...i, product: getProduct(i.productId) })).filter((i) => i.product);
  const total = items.reduce((s, i) => s + i.product.price * i.qty, 0);

  if (items.length === 0) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-20 text-center">
        <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-accent text-primary">
          <ShoppingCart className="h-9 w-9" />
        </div>
        <h1 className="mt-5 text-xl font-extrabold text-foreground">سبد خرید شما خالی است</h1>
        <p className="mt-2 text-sm text-muted-foreground">برای شروع، محصولات مورد نظر خود را اضافه کنید.</p>
        <Link to="/products" className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-primary-foreground">
          مشاهده محصولات <ArrowLeft className="h-4 w-4" />
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="mb-5 text-2xl font-extrabold text-foreground">سبد خرید</h1>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {items.map((i) => (
            <div key={i.productId} className="flex items-center gap-3 rounded-2xl border border-border bg-card p-3 shadow-soft">
              <Link to={`/product/${i.product.id}`}><ProductImage product={i.product} size={72} /></Link>
              <div className="min-w-0 flex-1">
                <Link to={`/product/${i.product.id}`} className="line-clamp-1 text-sm font-bold text-foreground hover:text-primary">{i.product.name}</Link>
                <p className="mt-0.5 text-xs text-muted-foreground">{i.product.generic}</p>
                <p className="mt-1 text-sm font-extrabold text-primary">{formatPrice(i.product.price * i.qty)}</p>
              </div>
              <QuantitySelector value={i.qty} onChange={(q) => cart.setQty(i.productId, q)} size="sm" />
              <button onClick={() => cart.removeItem(i.productId)} className="flex h-9 w-9 items-center justify-center rounded-lg text-muted-foreground transition hover:bg-rose-50 hover:text-rose-500">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>

        <div className="h-fit rounded-2xl border border-border bg-card p-5 shadow-soft lg:sticky lg:top-20">
          <h3 className="text-sm font-bold text-foreground">خلاصه سفارش</h3>
          <div className="mt-3 space-y-2 text-sm">
            <div className="flex items-center justify-between text-muted-foreground">
              <span>تعداد اقلام</span>
              <span className="font-semibold text-foreground">{toFa(cart.count)} عدد</span>
            </div>
            <div className="flex items-center justify-between text-muted-foreground">
              <span>جمع کل</span>
              <span className="font-extrabold text-primary">{formatPrice(total)}</span>
            </div>
            <div className="flex items-center justify-between text-muted-foreground">
              <span>هزینه ارسال</span>
              <span className="text-emerald-600">رایگان</span>
            </div>
          </div>
          <button className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-primary py-3 text-sm font-bold text-primary-foreground transition hover:opacity-90">
            <Check className="h-5 w-5" /> ثبت سفارش
          </button>
          <button onClick={cart.clear} className="mt-2 w-full rounded-xl border border-border py-2.5 text-sm font-medium text-muted-foreground transition hover:bg-accent">
            خالی کردن سبد
          </button>
        </div>
      </div>
    </div>
  );
}