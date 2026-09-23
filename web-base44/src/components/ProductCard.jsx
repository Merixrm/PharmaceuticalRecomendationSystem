import React from "react";
import { Star, Plus, Check } from "lucide-react";
import { cn } from "@/lib/utils";
import ProductImage from "@/components/ProductImage";
import { formatPrice, toFa } from "@/data/demoData";
import { useCart } from "@/lib/cart-context";

export default function ProductCard({ product, compact = false }) {
  const cart = useCart();
  const inCart = cart.items.some((i) => i.productId === product.id);
  const outOfStock = product.stock === 0;

  const handleAdd = (e) => {
    e.preventDefault();
    cart.addItem(product.id, 1);
  };

  return (
    <div className="group relative flex flex-col rounded-2xl border border-border bg-card p-3 shadow-soft transition-all duration-300 hover:-translate-y-1 hover:shadow-card">
      <div className="relative overflow-hidden rounded-xl bg-muted/40">
        <ProductImage product={product} size={compact ? 120 : 150} />
        {product.popularity > 80 && (
          <span className="absolute top-2 right-2 rounded-full bg-amber-400/95 px-2 py-0.5 text-[11px] font-bold text-amber-950 shadow-sm">محبوب</span>
        )}
        {outOfStock && (
          <div className="absolute inset-0 flex items-center justify-center bg-white/70 backdrop-blur-[1px]">
            <span className="rounded-full bg-white px-3 py-1 text-xs font-bold text-muted-foreground shadow">ناموجود</span>
          </div>
        )}
      </div>
      <div className="mt-3 flex flex-1 flex-col">
        <span className="w-fit rounded bg-accent px-1.5 py-0.5 text-[11px] font-medium text-accent-foreground">{product.category}</span>
        <h3 className="mt-1.5 line-clamp-1 text-sm font-bold text-foreground">{product.name}</h3>
        <p className="mt-0.5 line-clamp-1 text-xs text-muted-foreground">{product.generic}</p>
        <div className="mt-1.5 flex items-center gap-2">
          <div className="flex items-center gap-0.5 text-amber-500">
            <Star className="h-3.5 w-3.5 fill-current" />
            <span className="text-xs font-semibold text-foreground">{toFa(product.rating)}</span>
          </div>
          <span className="text-[11px] text-muted-foreground">•</span>
          <span className="text-[11px] text-muted-foreground">{product.brand}</span>
        </div>
        <div className="mt-auto flex items-end justify-between pt-3">
          <span className="text-sm font-semibold text-primary">{formatPrice(product.price)}</span>
          <button
            onClick={handleAdd}
            disabled={outOfStock}
            className={cn(
              "flex h-9 w-9 items-center justify-center rounded-xl transition-all duration-200",
              inCart ? "bg-primary text-primary-foreground" : "bg-accent text-accent-foreground hover:bg-primary hover:text-primary-foreground",
              outOfStock && "cursor-not-allowed opacity-40"
            )}
            aria-label="افزودن به سبد"
          >
            {inCart ? <Check className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </div>
  );
}