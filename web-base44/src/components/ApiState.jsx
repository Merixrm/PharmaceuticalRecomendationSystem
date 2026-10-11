import React from "react";
import { AlertCircle, Loader2, RefreshCw } from "lucide-react";

// Render a React Query result: loading, error (with retry), empty, or children(data).
/**
 * @param {{
 *   query: any,
 *   isEmpty?: (data: any) => boolean,
 *   emptyText?: string,
 *   children: (data: any) => any,
 * }} props
 */
export default function ApiState({ query, isEmpty, emptyText = "موردی برای نمایش وجود ندارد.", children }) {
  if (query.isPending) {
    const modelLoading = query.failureReason?.status === 503;
    return (
      <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-dashed border-border bg-card/60 py-10 text-center">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
        <p className="text-sm text-muted-foreground">
          {modelLoading ? "مدل پیشنهاد در حال بارگذاری است؛ این کار چند دقیقه طول می‌کشد..." : "در حال دریافت اطلاعات..."}
        </p>
      </div>
    );
  }

  if (query.isError) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-rose-200 bg-rose-50/60 px-4 py-8 text-center">
        <AlertCircle className="h-6 w-6 text-rose-500" />
        <p className="text-sm text-rose-700">{query.error?.message || "خطا در دریافت اطلاعات"}</p>
        <button
          onClick={() => query.refetch()}
          className="flex items-center gap-1.5 rounded-xl border border-rose-200 bg-card px-3 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
        >
          <RefreshCw className="h-3.5 w-3.5" /> تلاش دوباره
        </button>
      </div>
    );
  }

  if (isEmpty?.(query.data)) {
    return (
      <div className="rounded-2xl border border-dashed border-border bg-card/60 py-8 text-center text-sm text-muted-foreground">
        {emptyText}
      </div>
    );
  }

  return children(query.data);
}
