import React, { useState } from "react";
import { Check, Search, X } from "lucide-react";
import { usePharmacies } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";
import ApiState from "@/components/ApiState";
import { faDigits, toFa } from "@/lib/format";
import { cn } from "@/lib/utils";

// Dialog for choosing the active pharmacy by its MainAccount_ID.
export default function PharmacySwitcher({ onClose }) {
  const { pharmacyId, setPharmacyId } = usePharmacyId();
  const [query, setQuery] = useState("");
  const pharmacies = usePharmacies(query.trim(), 30);

  const choose = (id) => {
    setPharmacyId(id);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center" role="dialog">
      <div className="absolute inset-0 bg-black/40 backdrop-blur-sm animate-fade-in" onClick={onClose} />
      <div className="relative z-10 flex max-h-[85vh] w-full max-w-md flex-col rounded-t-3xl bg-card p-5 shadow-pop animate-scale-in sm:rounded-3xl">
        <div className="mb-3 flex items-start justify-between">
          <div>
            <h3 className="text-base font-semibold text-foreground">انتخاب داروخانه</h3>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">
              تا زمانی که حساب کاربری به داروخانه متصل نشده، داروخانه را با نام یا کد آن انتخاب کنید.
            </p>
          </div>
          <button onClick={onClose} className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-border text-muted-foreground transition hover:bg-accent">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="relative mb-3">
          <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            autoFocus
            dir="ltr"
            inputMode="numeric"
            value={query}
            onChange={(e) => setQuery(e.target.value.replace(/[^\d]/g, ""))}
            placeholder="نام یا کد داروخانه"
            className="w-full rounded-xl border border-input bg-muted/40 py-2.5 pe-10 ps-4 text-sm outline-none focus:border-primary"
          />
        </div>

        <div className="-mx-1 flex-1 overflow-y-auto px-1 scrollbar-thin">
          <ApiState query={pharmacies} isEmpty={(d) => d.items.length === 0} emptyText="داروخانه‌ای با این نام یا کد پیدا نشد.">
            {(data) => (
              <div className="space-y-1.5">
                {data.items.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => choose(p.id)}
                    className={cn(
                      "flex w-full items-center justify-between rounded-xl border px-3 py-2.5 text-start transition",
                      p.id === pharmacyId ? "border-primary bg-primary/5" : "border-border hover:bg-accent"
                    )}
                  >
                    <div>
                      <p className="text-sm font-semibold text-foreground">{p.name}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {p.town ? `${p.town} • ` : ""}کد {faDigits(p.id)} • {toFa(p.invoiceCount)} فاکتور
                      </p>
                    </div>
                    {p.id === pharmacyId && <Check className="h-4 w-4 text-primary" />}
                  </button>
                ))}
                {data.total > data.items.length && (
                  <p className="pt-1 text-center text-[11px] text-muted-foreground">
                    {toFa(data.items.length)} مورد از {toFa(data.total)} داروخانه؛ برای یافتن بقیه نام یا کد را جستجو کنید.
                  </p>
                )}
              </div>
            )}
          </ApiState>
        </div>
      </div>
    </div>
  );
}
