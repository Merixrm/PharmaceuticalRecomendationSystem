import React, { useState } from "react";
import PharmacyCard from "@/components/public/PharmacyCard";
import { Search, MapPin } from "lucide-react";
import { pharmacies, toFa } from "@/data/demoData";

export default function Pharmacies() {
  const [query, setQuery] = useState("");
  const list = pharmacies.filter((p) => p.name.includes(query) || p.area.includes(query));
  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold text-foreground">داروخانه‌ها</h1>
        <p className="mt-1 text-sm text-muted-foreground">{toFa(pharmacies.length)} داروخانه معتبر — {toFa(list.length)} نتیجه</p>
      </div>
      <div className="relative mb-5 max-w-md">
        <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="جستجوی داروخانه یا منطقه..."
          className="w-full rounded-xl border border-input bg-card py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
        />
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((p) => (
          <PharmacyCard key={p.id} pharmacy={p} />
        ))}
      </div>
    </div>
  );
}