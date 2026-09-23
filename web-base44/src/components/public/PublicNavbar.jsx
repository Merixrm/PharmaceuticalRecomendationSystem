import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { Search, ShoppingCart, Menu, X, ChevronDown, Heart } from "lucide-react";
import Logo from "@/components/Logo";
import { useCart } from "@/lib/cart-context";
import { toFa } from "@/data/demoData";
import { cn } from "@/lib/utils";

const navLinks = [
  { to: "/", label: "خانه" },
  { to: "/products", label: "محصولات" },
  { to: "/categories", label: "دسته‌بندی‌ها" },
  { to: "/pharmacies", label: "داروخانه‌ها" },
  { to: "/about", label: "درباره ما" },
];

export default function PublicNavbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [query, setQuery] = useState("");
  const cart = useCart();
  const navigate = useNavigate();

  const submitSearch = (e) => {
    e.preventDefault();
    navigate(`/products?q=${encodeURIComponent(query)}`);
  };

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6 lg:px-8">
        <Link to="/" className="shrink-0">
          <Logo />
        </Link>

        <nav className="hidden items-center gap-1 lg:flex">
          {navLinks.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.to === "/"}
              className={({ isActive }) =>
                cn(
                  "rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive ? "bg-accent text-primary" : "text-muted-foreground hover:bg-accent/60 hover:text-foreground"
                )
              }
            >
              {l.label}
            </NavLink>
          ))}
        </nav>

        <form onSubmit={submitSearch} className="relative ms-auto hidden flex-1 md:block md:max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="جستجوی دارو، محصول یا دسته‌بندی..."
            className="w-full rounded-xl border border-input bg-muted/50 py-2.5 pe-10 ps-4 text-sm outline-none transition focus:border-primary focus:bg-card"
          />
        </form>

        <div className="flex items-center gap-2">
          <Link to="/cart" className="relative flex h-10 w-10 items-center justify-center rounded-xl text-foreground transition hover:bg-accent">
            <ShoppingCart className="h-5 w-5" />
            {cart.count > 0 && (
              <span className="absolute -top-0.5 -left-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold text-primary-foreground">
                {toFa(cart.count)}
              </span>
            )}
          </Link>
          <Link
            to="/pharmacy/dashboard"
            className="hidden rounded-xl border border-primary px-4 py-2 text-sm font-semibold text-primary transition hover:bg-primary/5 sm:block"
          >
            ورود
          </Link>
          <Link
            to="/pharmacy/dashboard"
            className="hidden rounded-xl bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground shadow-soft transition hover:opacity-90 sm:block"
          >
            ثبت‌نام
          </Link>
          <button
            onClick={() => setMobileOpen((v) => !v)}
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-border lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-border bg-card px-4 py-4 lg:hidden">
          <form onSubmit={submitSearch} className="relative mb-3">
            <Search className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="جستجوی دارو، محصول یا دسته‌بندی..."
              className="w-full rounded-xl border border-input bg-muted/50 py-2.5 pe-10 ps-4 text-sm outline-none"
            />
          </form>
          <div className="flex flex-col gap-1">
            {navLinks.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn("rounded-lg px-3 py-2.5 text-sm font-medium", isActive ? "bg-accent text-primary" : "text-muted-foreground")
                }
              >
                {l.label}
              </NavLink>
            ))}
            <Link to="/pharmacy/dashboard" className="mt-2 rounded-xl bg-primary px-4 py-2.5 text-center text-sm font-semibold text-primary-foreground">
              ورود / ثبت‌نام داروخانه
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}