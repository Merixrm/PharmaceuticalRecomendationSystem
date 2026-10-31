import React from "react";
import { ThumbsUp, ThumbsDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { useVote } from "@/lib/feedback";
import { usePharmacyId } from "@/lib/pharmacy-context";

// Like / dislike buttons of a suggestion; a disliked product is no longer suggested.
export default function VoteButtons({ suggestion, page, size = "md" }) {
  const { pharmacyId } = usePharmacyId();
  const [vote, setVote] = useVote(pharmacyId, suggestion, page);
  const box = size === "sm" ? "h-7 w-7" : "h-8 w-8";
  const icon = size === "sm" ? "h-3.5 w-3.5" : "h-4 w-4";
  return (
    <div className="flex items-center gap-1">
      <button
        onClick={() => setVote("like")}
        className={cn("flex items-center justify-center rounded-lg transition", box,
          vote === "like" ? "bg-emerald-50 text-emerald-600" : "text-muted-foreground hover:bg-accent hover:text-emerald-600")}
        aria-label="پیشنهاد مناسبی است"
        title="پیشنهاد مناسبی است"
      >
        <ThumbsUp className={icon} />
      </button>
      <button
        onClick={() => setVote("dislike")}
        className={cn("flex items-center justify-center rounded-lg transition", box,
          vote === "dislike" ? "bg-rose-50 text-rose-600" : "text-muted-foreground hover:bg-accent hover:text-rose-600")}
        aria-label="پیشنهاد مناسبی نیست"
        title="پیشنهاد مناسبی نیست؛ دیگر نشان داده نمی‌شود"
      >
        <ThumbsDown className={icon} />
      </button>
    </div>
  );
}
