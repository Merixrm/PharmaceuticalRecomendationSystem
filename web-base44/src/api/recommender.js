// Client for the Python recommendation API (api.py in the project root).
//
// By default requests go to the same origin under /rec-api: Vite proxies that
// path to the API in development (vite.config.js) and nginx proxies it in the
// Docker image (nginx.conf). Set VITE_REC_API_BASE_URL to call an API on
// another origin instead (the API must then allow it in API_CORS_ORIGINS).
import { keepPreviousData, useQuery } from "@tanstack/react-query";

const BASE_URL = (import.meta.env.VITE_REC_API_BASE_URL || "/rec-api").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function errorMessage(status, detail) {
  if (status === 503) return "مدل پیشنهاد در حال بارگذاری است. چند لحظه بعد دوباره تلاش کنید.";
  if (status === 404) return detail?.startsWith("Unknown pharmacy")
    ? "این داروخانه در داده‌ها پیدا نشد. داروخانه دیگری انتخاب کنید."
    : "مورد درخواستی پیدا نشد.";
  return `خطای سرویس پیشنهاد (${status})${detail ? `: ${detail}` : ""}`;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
    });
  } catch {
    throw new ApiError("ارتباط با سرویس پیشنهاد برقرار نشد. مطمئن شوید API در حال اجراست.", 0);
  }
  if (!response.ok) {
    let detail = "";
    try {
      detail = (await response.json()).detail || "";
    } catch {
      // Body is not JSON; the status code is enough.
    }
    throw new ApiError(errorMessage(response.status, typeof detail === "string" ? detail : ""), response.status);
  }
  return response.json();
}

const qs = (params) => new URLSearchParams(
  Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
).toString();

export const recApi = {
  health: () => request("/health"),
  meta: () => request("/meta"),
  pharmacies: (query = "", limit = 20) => request(`/pharmacies?${qs({ query, limit })}`),
  pharmacy: (id) => request(`/pharmacies/${id}`),
  suggestions: (id, topN = 12) => request(`/pharmacies/${id}/suggestions?${qs({ top_n: topN })}`),
  crossSell: (id, products, topN = 12) =>
    request(`/pharmacies/${id}/cross-sell`, {
      method: "POST",
      body: JSON.stringify({ products, top_n: topN }),
    }),
  reorders: (id) => request(`/pharmacies/${id}/reorders`),
  // Feedback events (see src/lib/feedback.js) and the pharmacy's votes.
  events: (id, events) =>
    request(`/pharmacies/${id}/events`, { method: "POST", body: JSON.stringify({ events }) }),
  votes: (id) => request(`/pharmacies/${id}/votes`),
  // The pharmacy's cart, kept by the API so it survives page reloads.
  cart: (id) => request(`/pharmacies/${id}/cart`),
  // keepalive lets the request finish while the page is being closed or reloaded.
  saveCart: (id, items, keepalive = false) =>
    request(`/pharmacies/${id}/cart`, { method: "PUT", body: JSON.stringify({ items }), keepalive }),
  history: (id, limit = 20, offset = 0) => request(`/pharmacies/${id}/history?${qs({ limit, offset })}`),
  // scope: "all", "bought" (generics the pharmacy bought) or "not_bought".
  nearbyTrends: (id, topN = 10, scope = "all") =>
    request(`/pharmacies/${id}/nearby-trends?${qs({ top_n: topN, scope })}`),
  // pharmacyId, when given, returns the stock of that pharmacy's serving warehouse.
  products: (query = "", limit = 24, offset = 0, pharmacyId, category) =>
    request(`/products?${qs({ query, limit, offset, pharmacy_id: pharmacyId, category })}`),
  categories: () => request("/categories"),
  product: (id, pharmacyId) => request(`/products/${id}?${qs({ pharmacy_id: pharmacyId })}`),
  rules: (limit = 50) => request(`/rules?${qs({ limit })}`),
};

// While the model is loading (503) keep retrying every 5 seconds for a few
// minutes; other errors are retried once.
const retry = (count, error) => (error?.status === 503 ? count < 60 : error?.status === 0 && count < 1);
const retryDelay = (_count, error) => (error?.status === 503 ? 5000 : 1000);

/**
 * @param {unknown[]} key
 * @param {() => Promise<any>} queryFn
 * @param {Record<string, any>} [options]
 * @returns {import("@tanstack/react-query").UseQueryResult<any, ApiError>}
 */
function useRecQuery(key, queryFn, options = {}) {
  return useQuery({ queryKey: ["rec", ...key], queryFn, retry, retryDelay, staleTime: 60_000, ...options });
}

const hasId = (id) => id !== null && id !== undefined;

// Poll the model status until it is ready (or failed).
export const useHealth = () =>
  useRecQuery(["health"], recApi.health, {
    staleTime: 0,
    refetchInterval: (query) => (query.state.data?.status === "ready" ? false : 5000),
  });

export const useMeta = () => useRecQuery(["meta"], recApi.meta, { staleTime: Infinity });

export const usePharmacies = (query = "", limit = 20, options = {}) =>
  useRecQuery(["pharmacies", query, limit], () => recApi.pharmacies(query, limit), {
    placeholderData: keepPreviousData,
    ...options,
  });

export const usePharmacy = (id) =>
  useRecQuery(["pharmacy", id], () => recApi.pharmacy(id), { enabled: hasId(id) });

export const useSuggestions = (id, topN = 12) =>
  useRecQuery(["suggestions", id, topN], () => recApi.suggestions(id, topN), { enabled: hasId(id) });

export const useCrossSell = (id, productIds, topN = 12) => {
  const basket = [...productIds].sort((a, b) => a - b);
  return useRecQuery(["cross-sell", id, basket, topN], () => recApi.crossSell(id, basket, topN), {
    enabled: hasId(id),
    placeholderData: keepPreviousData,
  });
};

export const useReorders = (id) =>
  useRecQuery(["reorders", id], () => recApi.reorders(id), { enabled: hasId(id) });

export const useHistory = (id, limit = 20, offset = 0) =>
  useRecQuery(["history", id, limit, offset], () => recApi.history(id, limit, offset), {
    enabled: hasId(id),
    placeholderData: keepPreviousData,
  });

export const useNearbyTrends = (id, topN = 10, scope = "all") =>
  useRecQuery(["nearby-trends", id, topN, scope], () => recApi.nearbyTrends(id, topN, scope), {
    enabled: hasId(id),
    placeholderData: keepPreviousData,
  });

export const useProducts = (query = "", limit = 24, offset = 0, { pharmacyId, category, ...options } = {}) =>
  useRecQuery(
    ["products", query, limit, offset, pharmacyId, category],
    () => recApi.products(query, limit, offset, pharmacyId, category),
    { placeholderData: keepPreviousData, ...options }
  );

export const useCategories = () => useRecQuery(["categories"], () => recApi.categories());
