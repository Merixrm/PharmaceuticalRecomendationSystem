import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { toFa } from "@/lib/format";

// Previous / next buttons for a list split into pages; hidden for one page.
export default function Pager({ page, pageCount, onChange }) {
  if (pageCount <= 1) return null;
  const button = "flex items-center gap-1 rounded-xl border border-border bg-card px-3 py-2 text-sm disabled:opacity-40";
  return (
    <div className="flex items-center justify-center gap-3">
      <button onClick={() => onChange(Math.max(0, page - 1))} disabled={page === 0} className={button}>
        <ChevronRight className="h-4 w-4" /> قبلی
      </button>
      <span className="text-sm text-muted-foreground">صفحه {toFa(page + 1)} از {toFa(pageCount)}</span>
      <button onClick={() => onChange(Math.min(pageCount - 1, page + 1))} disabled={page >= pageCount - 1} className={button}>
        بعدی <ChevronLeft className="h-4 w-4" />
      </button>
    </div>
  );
}
