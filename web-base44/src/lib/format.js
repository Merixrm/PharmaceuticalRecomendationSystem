// Display helpers for API data (Persian digits, Jalali dates, prices).

// Currency label for prices; the API converts the database's Rial to Toman.
const PRICE_UNIT = import.meta.env.VITE_PRICE_UNIT || "تومان";

const persianDigits = "۰۱۲۳۴۵۶۷۸۹";

// Replace Latin digits without grouping (for IDs and codes).
export function faDigits(value) {
  return String(value ?? "").replace(/\d/g, (d) => persianDigits[d]);
}

// Format a number with Persian digits and thousands separators.
export function toFa(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString("fa-IR");
}

export function formatPrice(value) {
  return value === null || value === undefined ? "قیمت نامشخص" : `${toFa(value)} ${PRICE_UNIT}`;
}

const dateFormat = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

// ISO date from the API -> Jalali date, e.g. ۱۴۰۵/۰۴/۰۷.
export function formatDate(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "—" : dateFormat.format(date);
}
