import React from "react";

export default function Logo({ size = 36, withText = true, light = false }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 48 48" fill="none">
        <rect width="48" height="48" rx="13" fill="#0d9488" />
        <path d="M24 11a13 13 0 1 0 0 26 13 13 0 0 0 0-26zm-3 8h6a5 5 0 0 1 0 10h-1.5v3h-3v-3H21a5 5 0 0 1 0-10zm0 3a2 2 0 0 0 0 4h1.5v-4H21zm4.5 4H24a2 2 0 0 0 0-4h1.5v4z" fill="#fff" />
      </svg>
      {withText && (
        <span className={`text-xl font-extrabold tracking-tight ${light ? "text-white" : "text-foreground"}`}>
          دارو<span className="text-primary">پلاس</span>
        </span>
      )}
    </div>
  );
}