import React, { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { Star, Check, Minus, Plus, ShoppingCart, ChevronLeft, Package, MapPin, Layers, Sparkles } from "lucide-react";
import ProductImage from "@/components/ProductImage";
import ProductCard from "@/components/ProductCard";
import SectionHeader from "@/components/SectionHeader";
import {
  getProduct,
  getGenericAlternatives,
  products,
  formatPrice,
  toFa,
} from "@/data/demoData";
import { useCart } from "@/lib/cart-context";
import { cn } from "@/lib/utils";

function InfoStrip({ icon: Icon, title, children }) {
  return (
    <div className="flex items-start gap-2.5 rounded-xl bg-muted/40 p-3">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
      <div>
        <p className="text-xs font-bold text-foreground">{title}</p>
        <p className="mt-0.5 text-xs leading-6 text-muted-foreground">{children}</p>
      </div>
    </div>
  );
}

export default function ProductDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const cart = useCart();
  const product = getProduct(id);
  const [qty, setQty] = useState(1);

  if (!product) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-20 text-center">
        <p className="text-lg font-bold text-foreground">محصول یافت نشد</p>
        <Link to="/products" className="mt-3 inline-block text-sm text-primary">بازگشت به محصولات</Link>
      </div>
    );
  }

  const alternatives = getGenericAlternatives(product.id);
  const similar = products.filter((p) => p.categoryId === product.categoryId && p.id !== product.id).slice(0, 4);
  const nearby = products.filter((p) => p.nearbyPercent > 75 && p.id !== product.id).slice(0, 4);
  const suggested = products.filter((p) => p.popularity > 70 && p.id !== product.id).slice(0, 4);
  const boughtTogether = products.slice(10, 13).filter((p) => p.id !== product.id);
  const inCart = cart.items.some((i) => i.productId === product.id);
  const outOfStock = product.stock === 0;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      {/* breadcrumb */}
      <nav className="mb-4 flex items-center gap-1 text-xs text-muted-foreground">
        <Link to="/" className="hover:text-primary">خانه</Link>
        <ChevronLeft className="h-3.5 w-3.5" />
        <Link to="/products" className="hover:text-primary">محصولات</Link>
        <ChevronLeft className="h-3.5 w-3.5" />
        <Link to={`/products?cat=${product.categoryId}`} className="hover:text-primary">{product.category}</Link>
        <ChevronLeft className="h-3.5 w-3.5" />
        <span className="truncate font-medium text-foreground">{product.name}</span>
      </nav>

      <div className="grid gap-8 lg:grid-cols-2">
        <div className="rounded-3xl border border-border bg-card p-4 shadow-soft">
          <div className="flex items-center justify-center rounded-2xl bg-muted/30 p-6">
            <ProductImage product={product} size={320} />
          </div>
        </div>

        <div>
          <span className="rounded-full bg-accent px-2.5 py-1 text-xs font-medium text-accent-foreground">{product.category}</span>
          <h1 className="mt-3 text-2xl font-extrabold text-foreground">{product.name}</h1>
          <p className="mt-1 text-sm text-muted-foreground">ژنریک: {product.generic}</p>
          <div className="mt-3 flex items-center gap-4">
            <span className="flex items-center gap-1 text-amber-500">
              <Star className="h-4 w-4 fill-current" />
              <span className="text-sm font-bold text-foreground">{toFa(product.rating)}</span>
            </span>
            <span className="text-sm text-muted-foreground">برند: {product.brand}</span>
            {product.stock > 0 ? (
              <span className="flex items-center gap-1 text-xs font-medium text-emerald-600"><Check className="h-4 w-4" /> موجود ({toFa(product.stock)} عدد)</span>
            ) : (
              <span className="text-xs font-medium text-rose-500">ناموجود</span>
            )}
          </div>

          <div className="mt-5 rounded-2xl bg-primary/5 p-4">
            <span className="text-xs text-muted-foreground">قیمت</span>
            <p className="text-3xl font-extrabold text-primary">{formatPrice(product.price)}</p>
          </div>

          <p className="mt-5 text-sm leading-7 text-muted-foreground">{product.description}</p>

          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <InfoStrip icon={Layers} title="داروی ژنریک">{product.generic}</InfoStrip>
            <InfoStrip icon={Package} title="برند">{product.brand}</InfoStrip>
            <InfoStrip icon={MapPin} title="محبوب در اطراف">{toFa(product.nearbyPercent)}٪ داروخانه‌های نزدیک</InfoStrip>
            <InfoStrip icon={Sparkles} title="محبوبیت">{toFa(product.popularity)}٪ از میان محصولات</InfoStrip>
          </div>

          {!outOfStock && (
            <div className="mt-6 flex items-center gap-3">
              <div className="flex items-center gap-1 rounded-xl border border-border bg-muted/40 p-1">
                <button onClick={() => setQty((q) => Math.max(1, q - 1))} className="flex h-10 w-10 items-center justify-center rounded-lg bg-card shadow-sm"><Minus className="h-4 w-4" /></button>
                <span className="w-10 text-center text-base font-bold tabular-nums">{toFa(qty)}</span>
                <button onClick={() => setQty((q) => Math.min(product.stock, q + 1))} className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm"><Plus className="h-4 w-4" /></button>
              </div>
              <button
                onClick={() => cart.addItem(product.id, qty)}
                className={cn(
                  "flex flex-1 items-center justify-center gap-2 rounded-xl py-3 text-sm font-bold transition",
                  inCart ? "bg-emerald-50 text-emerald-700" : "bg-primary text-primary-foreground hover:opacity-90"
                )}
              >
                <ShoppingCart className="h-5 w-5" />
                {inCart ? "به سبد اضافه شد" : "افزودن به سبد"}
              </button>
            </div>
          )}
        </div>
      </div>

      {/* برندهای جایگزین */}
      {alternatives.length > 0 && (
        <section className="mt-12">
          <SectionHeader title="برندهای جایگزین" subtitle="محصولات دیگر با همان داروی ژنریک" />
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {alternatives.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        </section>
      )}

      <section className="mt-12">
        <SectionHeader title="خریدهای پرتکرار باهم" subtitle="معمولاً همراه این محصول خریداری می‌شوند" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {boughtTogether.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      <section className="mt-12">
        <SectionHeader title="داروهای مشابه" subtitle="محصولات مرتبط در همین دسته" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {similar.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      <section className="mt-12">
        <SectionHeader title="محبوب در اطراف شما" subtitle="پرطرفدارترین محصولات در داروخانه‌های نزدیک" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {nearby.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>

      <section className="mt-12">
        <SectionHeader title="محصولات پیشنهادی" subtitle="بر اساس پربازدیدترین‌ها" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {suggested.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      </section>
    </div>
  );
}