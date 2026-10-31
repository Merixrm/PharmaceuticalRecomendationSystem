// Labels for the reason, level and section keys returned by the recommendation API.

export const suggestionReasons = {
  frequentBuy: "داروخانه شما این گروه دارویی (هر برندی) را زیاد خریده است",
  nearbyPopular: "در داروخانه‌های نزدیک شما خریداری می‌شود",
  cartTogether: "معمولاً همراه اقلام سبد فعلی خریداری می‌شود",
  popular: "در کل داروخانه‌ها پرفروش است",
  recent: "همین محصول را در ۳ ماه اخیر خریده‌اید",
  reorder: "زمان سفارش مجدد فرا رسیده است",
};

// Longer explanations shown in the "why this product?" dialog.
export const reasonDetails = {
  frequentBuy: "شما این گروه دارویی را، با هر برندی، دست‌کم در ۳ سفارش خریده‌اید",
  nearbyPopular: "داروخانه‌های شعاع ۱ کیلومتری شما این گروه دارویی را می‌خرند",
  cartTogether: "این گروه دارویی معمولاً همراه اقلام سبد فعلی شما خریداری می‌شود",
  popular: "این گروه دارویی در کل داروخانه‌ها پرفروش است",
  recent: "همین محصول (همین برند) را در ۳ ماه اخیر خریده‌اید",
  reorder: "بر اساس فاصله معمول خرید این گروه، زمان سفارش دوباره رسیده است",
};

export const suggestionLevels = {
  top: { label: "بسیار پیشنهادی", color: "#0d9488", bg: "#ccfbf1" },
  recommended: { label: "پیشنهادی", color: "#2563eb", bg: "#dbeafe" },
  trending: { label: "ترند اطراف شما", color: "#9333ea", bg: "#f3e8ff" },
  frequent: { label: "خرید پرتکرار", color: "#ea580c", bg: "#ffedd5" },
  reorder: { label: "سفارش مجدد", color: "#b45309", bg: "#fef3c7" },
};

// Sections of the new-order page, in display order.
export const crossSellSections = [
  { key: "reorder", title: "یادآوری سفارش مجدد", subtitle: "زمان سفارش دوباره این اقلام رسیده است" },
  { key: "association", title: "پیشنهاد برای تکمیل سفارش", subtitle: "بر اساس اقلام سبد فعلی شما" },
  { key: "history", title: "بر اساس سابقه خرید داروخانه شما", subtitle: "اقلامی که قبلاً سفارش داده‌اید" },
  { key: "nearby", title: "پیشنهادهای دیگر برای شما", subtitle: "بر اساس داروخانه‌های مشابه و نزدیک و الگوی خرید شما" },
];

