// What users do with the suggestions, sent to the API's feedback log (a local
// file on the server, never the sales database): impressions, opened
// details, additions to the order and like / dislike votes.
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { recApi } from "@/api/recommender";

// Suggestions already reported as shown in this browser session.
const shown = new Set();

const toEvent = (suggestion, type, page) => ({
  type,
  productId: suggestion.product.id,
  page,
  recommendationType: suggestion.type,
  rank: suggestion.rank,
  score: suggestion.score,
  reasons: suggestion.reasons,
});

// Send events without blocking the page; a lost event is not worth an error.
export function logEvents(pharmacyId, events) {
  if (pharmacyId === null || pharmacyId === undefined || events.length === 0) return;
  recApi.events(pharmacyId, events).catch(() => {});
}

export function logEvent(pharmacyId, suggestion, type, page) {
  logEvents(pharmacyId, [toEvent(suggestion, type, page)]);
}

// Report each suggestion of a page as shown, once per session.
export function useImpressions(pharmacyId, suggestions, page) {
  useEffect(() => {
    const fresh = (suggestions ?? []).filter((s) => {
      const key = `${pharmacyId}|${page}|${s.id}`;
      if (shown.has(key)) return false;
      shown.add(key);
      return true;
    });
    logEvents(pharmacyId, fresh.map((s) => toEvent(s, "impression", page)));
  }, [pharmacyId, suggestions, page]);
}

// The user's vote on a suggestion: "like", "dislike" or null. Voting the
// same way again withdraws the vote; a dislike removes the product from the
// lists, which are reloaded.
export function useVote(pharmacyId, suggestion, page) {
  const [vote, setVoteState] = useState(suggestion.vote ?? null);
  const queryClient = useQueryClient();
  const setVote = (next) => {
    const value = next === vote ? null : next;
    setVoteState(value);
    logEvent(pharmacyId, suggestion, value ?? "clear", page);
    if (value === "dislike" || vote === "dislike") {
      for (const key of ["suggestions", "reorders", "cross-sell"]) {
        queryClient.invalidateQueries({ queryKey: ["rec", key, pharmacyId] });
      }
    }
  };
  return [vote, setVote];
}
