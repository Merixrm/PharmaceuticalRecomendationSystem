import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  Sparkles,
  ShoppingCart,
  RotateCw,
  Package,
  History,
  TrendingUp,
  FlaskConical,
  User,
  Menu,
  X,
  Bell,
  LogOut,
  ArrowLeftRight,
  Info,
  Loader2,
  AlertTriangle } from
"lucide-react";
import Logo from "@/components/Logo";
import PharmacySwitcher from "@/components/pharmacy/PharmacySwitcher";
import { useCart } from "@/lib/cart-context";
import { usePharmacyId } from "@/lib/pharmacy-context";
import { useHealth, useMeta, usePharmacy, useReorders, useSuggestions } from "@/api/recommender";
import { faDigits, toFa } from "@/lib/format";
import { cn } from "@/lib/utils";

function ActivePharmacyCard({ pharmacyId, pharmacy, onSwitch }) {
  return (
    <div className="mx-4 mb-4 rounded-xl bg-accent/60 p-3">
      <div className="flex items-center justify-between">
        <p className="text-xs text-muted-foreground">داروخانه فعال</p>
        <button onClick={onSwitch} className="flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline">
          <ArrowLeftRight className="h-3 w-3" /> تغییر
        </button>
      </div>
      <p className="mt-0.5 line-clamp-2 text-sm font-semibold text-foreground">
        {pharmacy?.name ?? (pharmacyId ? `داروخانه ${faDigits(pharmacyId)}` : "انتخاب نشده")}
      </p>
      {pharmacy && (
        <p className="mt-0.5 text-[11px] text-muted-foreground">
          {pharmacy.town ? `${pharmacy.town} • ` : ""}{toFa(pharmacy.neighborCount)} داروخانه نزدیک
        </p>
      )}
    </div>
  );
}

// Model status from /rec-api/health: shown until the model is ready.
function ModelStatus() {
  const health = useHealth();
  const status = health.data?.status;
  if (status === "ready") return null;
  if (health.isError || status === "error") {
    return (
      <div className="mb-5 flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs leading-6 text-rose-700">
        <AlertTriangle className="mt-1 h-4 w-4 shrink-0" />
        <p>
          سرویس پیشنهاد در دسترس نیست. {health.data?.error ? <span dir="ltr">({health.data.error})</span> : health.error?.message}
        </p>
      </div>
    );
  }
  return (
    <div className="mb-5 flex items-center gap-2 rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs leading-6 text-sky-800">
      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
      <p>مدل پیشنهاد در حال ساخته شدن از داده‌های فروش است (حدود دو دقیقه پس از روشن شدن سرور). صفحه‌ها پس از آماده شدن خودکار پر می‌شوند.</p>
    </div>
  );
}

// Shown while product names and prices are missing from the data.
function DataNotice() {
  const meta = useMeta();
  const [hidden, setHidden] = useState(false);
  if (hidden || !meta.data || meta.data.catalogProductCount > 0) return null;
  return (
    <div className="mb-5 flex items-start gap-2 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-6 text-amber-800">
      <Info className="mt-1 h-4 w-4 shrink-0" />
      <p className="flex-1">
        پیشنهادها از داده واقعی فروش ساخته می‌شوند، اما نام، قیمت و موجودی محصولات هنوز وارد سیستم نشده است
        (فایل <span dir="ltr">Data/Products.csv</span>)؛ به همین دلیل محصولات با شناسه نمایش داده می‌شوند.
      </p>
      <button onClick={() => setHidden(true)} className="shrink-0 rounded-lg p-1 hover:bg-amber-100" aria-label="بستن">
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}


export default function PharmacyLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [switcherOpen, setSwitcherOpen] = useState(false);
  const [search, setSearch] = useState("");
  const cart = useCart();
  const navigate = useNavigate();
  const { pharmacyId } = usePharmacyId();
  const pharmacy = usePharmacy(pharmacyId).data;
  const suggestions = useSuggestions(pharmacyId).data;
  const reorders = useReorders(pharmacyId).data;

  const navItems = [
    { to: "/", label: "داشبورد", icon: LayoutDashboard },
    { to: "/suggestions", label: "پیشنهادها", icon: Sparkles, badge: suggestions?.items.filter((s) => s.type === "regular").length },
    { to: "/new-order", label: "سفارش جدید", icon: ShoppingCart, badge: cart.items.length },
    { to: "/reorder", label: "یادآوری سفارش مجدد", icon: RotateCw, badge: reorders?.items.length },
    { to: "/products", label: "محصولات", icon: Package },
    { to: "/history", label: "تاریخچه خرید", icon: History },
    { to: "/trends", label: "روندهای اطراف", icon: TrendingUp },
    { to: "/knowledge-graph", label: "گراف دانش دارویی", icon: FlaskConical },
    { to: "/profile", label: "پروفایل", icon: User },
  ];

  const submitSearch = (e) => {
    e.preventDefault();
    navigate(`/products?query=${encodeURIComponent(search.trim())}`);
  };

  return (
    <div className="flex min-h-screen bg-muted/30">
      {/* سایدبار دسکتاپ */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-l border-sidebar-border bg-sidebar lg:flex rounded">
        <div className="flex h-16 items-center px-5">
          <Link to="/"><Logo /></Link>
        </div>
        <ActivePharmacyCard pharmacyId={pharmacyId} pharmacy={pharmacy} onSwitch={() => setSwitcherOpen(true)} />
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 scrollbar-thin">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors",
                  isActive ? "bg-primary text-primary-foreground shadow-soft" : "text-sidebar-foreground hover:bg-sidebar-accent"
                )
                }>
                <Icon className="h-[18px] w-[18px]" />
                <span className="flex-1">{item.label}</span>
                {item.badge ?
                <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary/10 px-1.5 text-[11px] font-semibold text-primary">
                    {toFa(item.badge)}
                  </span> :
                null}
              </NavLink>);
          })}
        </nav>
        <div className="border-t border-sidebar-border p-3">
          <button onClick={() => navigate("/")} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-muted-foreground transition hover:bg-sidebar-accent">
            <LogOut className="h-[18px] w-[18px]" />
            خروج
          </button>
        </div>
      </aside>

      {/* محتوای اصلی */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border bg-card/80 px-4 backdrop-blur-md sm:px-6">
          <button onClick={() => setMobileOpen(true)} className="flex h-10 w-10 items-center justify-center rounded-xl border border-border lg:hidden">
            <Menu className="h-5 w-5" />
          </button>
          <form onSubmit={submitSearch} className="relative hidden flex-1 md:block">
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="جستجوی محصول..." className="w-full max-w-md rounded-xl border border-input bg-muted/40 py-2.5 ps-4 pe-4 text-sm outline-none focus:border-primary" />
          </form>
          <div className="ms-auto flex items-center gap-2">
            <button className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-border text-foreground transition hover:bg-accent">
              <Bell className="h-5 w-5" />
              <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-primary" />
            </button>
            <Link to="/new-order" className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-border text-foreground transition hover:bg-accent">
              <ShoppingCart className="h-5 w-5" />
              {cart.count > 0 &&
              <span className="absolute -top-0.5 -left-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-semibold text-primary-foreground">
                  {toFa(cart.count)}
                </span>
              }
            </Link>
            <button onClick={() => setSwitcherOpen(true)} className="flex items-center gap-2.5 rounded-xl border border-border px-2 py-1.5 transition hover:bg-accent">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-sm font-semibold text-primary-foreground">د</div>
              <div className="hidden text-start text-xs sm:block">
                <p className="max-w-48 truncate text-foreground">
                  {pharmacy?.name ?? (pharmacyId ? `داروخانه ${faDigits(pharmacyId)}` : "انتخاب داروخانه")}
                </p>
                <p className="text-muted-foreground">تغییر داروخانه</p>
              </div>
            </button>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <ModelStatus />
          <DataNotice />
          <Outlet />
        </main>
      </div>

      {/* سایدبار موبایل */}
      {mobileOpen &&
      <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 right-0 flex w-72 flex-col bg-sidebar shadow-pop animate-slide-in">
            <div className="flex h-16 items-center justify-between px-5">
              <Logo />
              <button onClick={() => setMobileOpen(false)} className="flex h-9 w-9 items-center justify-center rounded-lg border border-border">
                <X className="h-5 w-5" />
              </button>
            </div>
            <ActivePharmacyCard pharmacyId={pharmacyId} pharmacy={pharmacy} onSwitch={() => { setMobileOpen(false); setSwitcherOpen(true); }} />
            <nav className="flex-1 space-y-1 overflow-y-auto px-3">
              {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors",
                    isActive ? "bg-primary text-primary-foreground" : "text-sidebar-foreground hover:bg-sidebar-accent"
                  )
                  }>
                    <Icon className="h-[18px] w-[18px]" />
                    <span className="flex-1">{item.label}</span>
                    {item.badge ?
                  <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary/10 px-1.5 text-[11px] font-semibold text-primary">
                        {toFa(item.badge)}
                      </span> :
                  null}
                  </NavLink>);
            })}
            </nav>
          </aside>
        </div>
      }

      {switcherOpen && <PharmacySwitcher onClose={() => setSwitcherOpen(false)} />}
    </div>);
}