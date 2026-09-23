import React from "react";

const palette = {
  antibiotic: ["#ccfbf1", "#0d9488"],
  pain: ["#dbeafe", "#2563eb"],
  cardio: ["#ffe4e6", "#e11d48"],
  gastro: ["#fef3c7", "#f59e0b"],
  vitamin: ["#dcfce7", "#16a34a"],
  skin: ["#f3e8ff", "#9333ea"],
  cold: ["#cffafe", "#0891b2"],
  diabetes: ["#ede9fe", "#7c3aed"],
  respiratory: ["#e0f2fe", "#0ea5e9"],
  pediatric: ["#ffe4e6", "#f43f5e"],
};

function PillIcon({ color }) {
  return (
    <g transform="translate(40 40) rotate(-25)">
      <rect x="-22" y="-9" width="44" height="18" rx="9" fill={color} opacity="0.92" />
      <rect x="-22" y="-9" width="22" height="18" rx="9" fill="#ffffff" opacity="0.55" />
    </g>
  );
}
function LeafIcon({ color }) {
  return <path d="M40 24c-12 0-20 8-20 18 0 4 2 8 4 10-2-12 4-20 16-22-8-2-16 0-20 6 2-8 8-12 20-12z" fill={color} opacity="0.9" />;
}
function HeartIcon({ color }) {
  return <path d="M40 58c-10-7-18-13-18-22 0-6 5-10 10-10 4 0 7 2 8 5 1-3 4-5 8-5 5 0 10 4 10 10 0 9-8 15-18 22z" fill={color} opacity="0.9" />;
}
function DropIcon({ color }) {
  return <path d="M40 22c8 10 14 16 14 24a14 14 0 1 1-28 0c0-8 6-14 14-24z" fill={color} opacity="0.9" />;
}
function WindIcon({ color }) {
  return (
    <g stroke={color} strokeWidth="4" strokeLinecap="round" fill="none" opacity="0.9">
      <path d="M22 34h26a6 6 0 1 0-6-6" />
      <path d="M18 44h32a7 7 0 1 1-7 7" />
      <path d="M24 54h14a5 5 0 1 0-5-5" />
    </g>
  );
}
function BabyIcon({ color }) {
  return (
    <g fill={color} opacity="0.9">
      <circle cx="40" cy="34" r="12" />
      <path d="M40 48c-12 0-20 6-20 14h40c0-8-8-14-20-14z" />
    </g>
  );
}
function SparkIcon({ color }) {
  return <path d="M40 18l5 14 14 5-14 5-5 14-5-14-14-5 14-5z" fill={color} opacity="0.9" />;
}
function StomachIcon({ color }) {
  return <path d="M52 28c-8-6-22-4-26 6-3 8 2 16 0 22-2 6 6 8 10 4 6-6 4-14 10-18 4-3 8-8 6-14z" fill={color} opacity="0.9" />;
}

const icons = {
  antibiotic: PillIcon,
  pain: SparkIcon,
  cardio: HeartIcon,
  gastro: StomachIcon,
  vitamin: LeafIcon,
  skin: SparkIcon,
  cold: WindIcon,
  diabetes: DropIcon,
  respiratory: WindIcon,
  pediatric: BabyIcon,
};

export default function ProductImage({ product, size = 150, rounded = "rounded-xl" }) {
  const catId = product?.categoryId || "vitamin";
  const [bg, fg] = palette[catId] || palette.vitamin;
  const Icon = icons[catId] || SparkIcon;
  const seed = product?.seed || 1;
  const angle = (seed * 37) % 360;

  return (
    <svg viewBox="0 0 80 80" width={size} height={size} className={rounded} style={{ display: "block" }}>
      <defs>
        <linearGradient id={`pg-${product?.id || seed}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={bg} />
          <stop offset="1" stopColor="#ffffff" />
        </linearGradient>
      </defs>
      <rect width="80" height="80" fill={`url(#pg-${product?.id || seed})`} />
      <circle cx="62" cy="18" r="14" fill={fg} opacity="0.08" />
      <circle cx="18" cy="64" r="10" fill={fg} opacity="0.06" />
      <g transform={`rotate(${angle - 180} 40 40)`} opacity="0.95">
        <Icon color={fg} />
      </g>
    </svg>
  );
}