import React from "react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

const icons = {
  antibiotic: "M16 8a8 8 0 1 0 0 16 8 8 0 0 0 0-16zm-3 5h6a3 3 0 0 1 0 6h-1v2h-3v-2h-2a3 3 0 0 1 0-6z",
};

export default function CategoryCard({ category, to }) {
  const IconBox = ({ color }) => (
    <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 8v8M8 12h8" />
    </svg>
  );
  return (
    <Link
      to={to || `/categories?cat=${category.id}`}
      className="group flex flex-col items-center gap-2 rounded-2xl border border-border bg-card p-4 shadow-soft transition-all duration-300 hover:-translate-y-1 hover:shadow-card"
    >
      <span
        className="flex h-14 w-14 items-center justify-center rounded-2xl transition-transform duration-300 group-hover:scale-110"
        style={{ background: `${category.color}1a` }}
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-full" style={{ background: category.color }}>
          <IconBox color="#fff" />
        </span>
      </span>
      <span className="text-center text-xs font-bold text-foreground sm:text-sm">{category.name}</span>
    </Link>
  );
}