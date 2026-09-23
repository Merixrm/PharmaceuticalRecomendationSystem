import React from "react";
import { Star, MapPin, BadgeCheck, ShoppingBag } from "lucide-react";
import { toFa } from "@/data/demoData";

export default function PharmacyCard({ pharmacy }) {
  return (
    <div className="flex flex-col rounded-2xl border border-border bg-card p-4 shadow-soft transition hover:-translate-y-1 hover:shadow-card">
      <div className="flex items-center gap-3">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-accent text-lg font-extrabold text-primary">
          {pharmacy.name.replace("داروخانه ", "").charAt(0)}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <h3 className="line-clamp-1 text-sm font-bold text-foreground">{pharmacy.name}</h3>
            {pharmacy.verified && <BadgeCheck className="h-4 w-4 shrink-0 text-primary" />}
          </div>
          <p className="mt-0.5 flex items-center gap-1 text-xs text-muted-foreground">
            <MapPin className="h-3.5 w-3.5" /> {pharmacy.area}
          </p>
        </div>
      </div>
      <div className="mt-3 flex items-center justify-between border-t border-border pt-3 text-xs">
        <span className="flex items-center gap-1 font-semibold text-amber-500">
          <Star className="h-3.5 w-3.5 fill-current" /> {toFa(pharmacy.rating)}
        </span>
        <span className="flex items-center gap-1 text-muted-foreground">
          <ShoppingBag className="h-3.5 w-3.5" /> {toFa(pharmacy.orders)} سفارش
        </span>
      </div>
    </div>
  );
}