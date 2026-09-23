import React from "react";
import CategoryCard from "@/components/public/CategoryCard";
import { categories, products, toFa } from "@/data/demoData";

export default function Categories() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold text-foreground">دسته‌بندی محصولات</h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(categories.length)} دسته دارویی — بر اساس نیاز خود انتخاب کنید</p>
      </div>
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {categories.map((c) => (
          <div key={c.id} className="flex flex-col gap-3">
            <CategoryCard category={c} to={`/products?cat=${c.id}`} />
            <p className="px-1 text-center text-[11px] text-muted-foreground">{toFa(products.filter((p) => p.categoryId === c.id).length)} محصول</p>
          </div>
        ))}
      </div>
    </div>
  );
}