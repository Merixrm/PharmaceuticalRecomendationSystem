import React from "react";
import { X, Box, Pill, Layers, Tag, FlaskConical, Factory, Network } from "lucide-react";
import { getNodeInfo } from "@/data/pharmaGraphData";

function Row({ icon: Icon, label, value }) {
  return (
    <div className="flex items-start gap-2 rounded-lg bg-muted/40 px-3 py-2">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
      <div className="min-w-0 flex-1">
        <p className="text-[11px] text-muted-foreground">{label}</p>
        <p className="text-sm text-foreground">{value || "Unavailable"}</p>
      </div>
    </div>
  );
}

function NavChip({ color, label, onClick }) {
  return (
    <button
      onClick={onClick}
      className="inline-flex items-center gap-1.5 rounded-full bg-muted/50 px-2.5 py-1 text-[11px] text-foreground transition hover:bg-accent"
    >
      <span className="h-2 w-2 rounded-full" style={{ background: color }} />
      {label}
    </button>
  );
}

function StaticChip({ color, label }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-muted/50 px-2.5 py-1 text-[11px] text-foreground">
      <span className="h-2 w-2 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

const TYPE_META = {
  category: { icon: Layers, label: "دسته‌بندی" },
  class: { icon: FlaskConical, label: "کلاس دارویی" },
  generic: { icon: Pill, label: "داروی ژنریک" },
  product: { icon: Box, label: "محصول تجاری" },
};

export default function NodeDetailPanel({ selectedId, onClear, onSelectNode }) {
  if (!selectedId) {
    return (
      <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
        <div className="flex items-center gap-2 text-primary">
          <Layers className="h-5 w-5" />
          <h3 className="text-sm font-semibold text-foreground">گراف دانش دارویی</h3>
        </div>
        <p className="mt-3 text-xs leading-6 text-muted-foreground">
          یک گراف چهار سطحی از داروهای واقعی: دسته‌بندی، کلاس دارویی، داروی ژنریک و محصول تجاری.
          روی هر نود کلیک کنید تا اطلاعات آن و مسیر کامل از دسته تا محصول نمایش داده شود.
        </p>
        <div className="mt-4 space-y-2 text-xs text-muted-foreground">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#0d9488]" />
            <span>دسته‌بندی (بزرگ‌ترین)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#7c3aed]" />
            <span>کلاس دارویی (متوسط)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#2563eb]" />
            <span>داروی ژنریک (کوچک)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-slate-400" />
            <span>محصول تجاری (کوچک‌ترین)</span>
          </div>
        </div>
      </div>
    );
  }

  const info = getNodeInfo(selectedId);
  if (!info) return null;
  const meta = TYPE_META[info.type];
  const Icon = meta.icon;

  return (
    <div className="rounded-2xl border border-border bg-card p-5 shadow-soft">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          <span
            className="flex h-8 w-8 items-center justify-center rounded-lg text-white"
            style={{ background: info.color }}
          >
            <Icon className="h-4 w-4" />
          </span>
          <span className="rounded-md bg-muted/60 px-2 py-0.5 text-[11px] text-muted-foreground">{meta.label}</span>
        </div>
        <button onClick={onClear} className="text-muted-foreground hover:text-foreground"><X className="h-4 w-4" /></button>
      </div>

      {info.type === "category" && (
        <div className="mt-4 space-y-3">
          <div>
            <h3 className="text-lg font-semibold text-foreground">{info.name}</h3>
            <p className="text-xs text-muted-foreground">{info.nameEn}</p>
            <p className="mt-2 text-xs leading-6 text-muted-foreground">{info.description}</p>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Row icon={FlaskConical} label="کلاس‌های دارویی" value={info.classCount} />
            <Row icon={Pill} label="ژنریک‌ها" value={info.genericCount} />
          </div>
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">کلاس‌های دارویی این دسته</p>
            <div className="flex flex-wrap gap-1.5">
              {info.classes.map((cl) => (
                <NavChip key={cl.id} color={cl.color} label={cl.nameFa} onClick={() => onSelectNode?.(cl.id)} />
              ))}
            </div>
          </div>
        </div>
      )}

      {info.type === "class" && (
        <div className="mt-4 space-y-3">
          <div>
            <h3 className="text-lg font-semibold text-foreground">{info.nameFa}</h3>
            <p className="text-xs text-muted-foreground">{info.nameEn}</p>
            <p className="mt-2 text-xs leading-6 text-muted-foreground">{info.description}</p>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Row icon={Network} label="دسته‌بندی‌ها" value={info.categoryCount} />
            <Row icon={Pill} label="ژنریک‌ها" value={info.genericCount} />
          </div>
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">دسته‌بندی‌های مرتبط</p>
            <div className="flex flex-wrap gap-1.5">
              {info.categories.map((c) => (
                <NavChip key={c.id} color={c.color} label={c.name} onClick={() => onSelectNode?.(c.id)} />
              ))}
            </div>
          </div>
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">ژنریک‌های این کلاس</p>
            <div className="flex flex-wrap gap-1.5">
              {info.generics.map((g) => (
                <NavChip key={g.id} color="#2563eb" label={g.name} onClick={() => onSelectNode?.(g.id)} />
              ))}
            </div>
          </div>
        </div>
      )}

      {info.type === "generic" && (
        <div className="mt-4 space-y-3">
          <div>
            <h3 className="text-lg font-semibold text-foreground">{info.name}</h3>
            {info.nameFa && <p className="text-xs text-muted-foreground">{info.nameFa}</p>}
          </div>
          <Row icon={FlaskConical} label="ماده مؤثره" value={info.activeIngredient} />
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">کلاس‌های دارویی</p>
            <div className="flex flex-wrap gap-1.5">
              {info.classes.map((cl) => (
                <NavChip key={cl.id} color={cl.color} label={cl.nameFa} onClick={() => onSelectNode?.(cl.id)} />
              ))}
            </div>
          </div>
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">دسته‌بندی‌ها</p>
            <div className="flex flex-wrap gap-1.5">
              {info.categories.map((c) => (
                <NavChip key={c.id} color={c.color} label={c.name} onClick={() => onSelectNode?.(c.id)} />
              ))}
            </div>
          </div>
          <Row icon={Box} label="تعداد محصولات تجاری" value={info.productCount} />
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">محصولات</p>
            <div className="flex flex-wrap gap-1.5">
              {info.products.map((p) => (
                <NavChip key={p.id} color="#94a3b8" label={p.brandName} onClick={() => onSelectNode?.(p.id)} />
              ))}
            </div>
          </div>
        </div>
      )}

      {info.type === "product" && (
        <div className="mt-4 space-y-3">
          <h3 className="text-lg font-semibold text-foreground">{info.brandName}</h3>
          <Row icon={Pill} label="داروی ژنریک" value={info.generics.map((g) => g.name).join(" + ")} />
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">کلاس‌های دارویی</p>
            <div className="flex flex-wrap gap-1.5">
              {info.classes.map((cl) => (
                <NavChip key={cl.id} color={cl.color} label={cl.nameFa} onClick={() => onSelectNode?.(cl.id)} />
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Row icon={Tag} label="قدرت" value={info.strength} />
            <Row icon={FlaskConical} label="فرم دارویی" value={info.dosageForm} />
          </div>
          <Row icon={Factory} label="تولیدکننده" value={info.manufacturer} />
          <div>
            <p className="mb-1.5 text-[11px] text-muted-foreground">دسته‌بندی‌ها</p>
            <div className="flex flex-wrap gap-1.5">
              {info.categories.map((c) => (
                <StaticChip key={c.id} color={c.color} label={c.name} />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}