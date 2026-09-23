// داده‌های دمو برای پلتفرم داروپلاس

export const categories = [
  { id: "antibiotic", name: "آنتی‌بیوتیک", icon: "pill", color: "#0d9488", desc: "داروهای ضد عفونت و باکتری" },
  { id: "pain", name: "مسکن و ضدالتهاب", icon: "activity", color: "#2563eb", desc: "تسکین درد و کاهش التهاب" },
  { id: "cardio", name: "قلب و عروق", icon: "heart", color: "#e11d48", desc: "سلامت قلب و فشار خون" },
  { id: "gastro", name: "گوارش و معده", icon: "stomach", color: "#f59e0b", desc: "مشکلات گوارشی و معده" },
  { id: "vitamin", name: "ویتامین و مکمل", icon: "leaf", color: "#16a34a", desc: "مکمل‌های غذایی و ویتامین" },
  { id: "skin", name: "پوست و مو", icon: "sparkles", color: "#9333ea", desc: "مراقبت از پوست و مو" },
  { id: "cold", name: "سرماخوردگی", icon: "wind", color: "#0891b2", desc: "درمان سرماخوردگی و آنفلوآنزا" },
  { id: "diabetes", name: "دیابت", icon: "droplet", color: "#7c3aed", desc: "کنترل قند خون" },
  { id: "respiratory", name: "تنفسی", icon: "wind", color: "#0ea5e9", desc: "آسم و مشکلات تنفسی" },
  { id: "pediatric", name: "کودکان", icon: "baby", color: "#f43f5e", desc: "داروهای مخصوص کودکان" },
];

export const generics = [
  { id: "amoxicillin", name: "آموکسی‌سیلین", categoryId: "antibiotic" },
  { id: "cefalexin", name: "سفالکسین", categoryId: "antibiotic" },
  { id: "azithromycin", name: "آزیترومایسین", categoryId: "antibiotic" },
  { id: "paracetamol", name: "استامینوفن", categoryId: "pain" },
  { id: "ibuprofen", name: "ایبوپروفن", categoryId: "pain" },
  { id: "diclofenac", name: "دیکلوفناک", categoryId: "pain" },
  { id: "atorvastatin", name: "آتورواستاتین", categoryId: "cardio" },
  { id: "amlodipine", name: "آملودیپین", categoryId: "cardio" },
  { id: "losartan", name: "لوزارتان", categoryId: "cardio" },
  { id: "omeprazole", name: "امپرازول", categoryId: "gastro" },
  { id: "famotidine", name: "فاموتیدین", categoryId: "gastro" },
  { id: "metoclopramide", name: "متوکلوپرامید", categoryId: "gastro" },
  { id: "vitaminD", name: "ویتامین D3", categoryId: "vitamin" },
  { id: "iron", name: "آهن", categoryId: "vitamin" },
  { id: "calcium", name: "کلسیم", categoryId: "vitamin" },
  { id: "vitaminC", name: "ویتامین C", categoryId: "vitamin" },
  { id: "cetirizine", name: "ستیریزین", categoryId: "skin" },
  { id: "loratadine", name: "لوراتادین", categoryId: "skin" },
  { id: "acyclovir", name: "آسیکلوویر", categoryId: "skin" },
  { id: "pseudoephedrine", name: "سودوافدرین", categoryId: "cold" },
  { id: "dextromethorphan", name: "دکسترومتورفان", categoryId: "cold" },
  { id: "metformin", name: "متفورمین", categoryId: "diabetes" },
  { id: "glibenclamide", name: "گلی‌بن‌کلامید", categoryId: "diabetes" },
  { id: "salbutamol", name: "سالبوتامول", categoryId: "respiratory" },
  { id: "budesonide", name: "بودزوناید", categoryId: "respiratory" },
  { id: "pedParacetamol", name: "استامینوفن کودکان", categoryId: "pediatric" },
  { id: "pedIbuprofen", name: "ایبوپروفن کودکان", categoryId: "pediatric" },
];

const brandNames = {
  amoxicillin: ["مولد-آموکسی‌سیلین", "آموکسی‌سیلین رازک", "هیموکسی"],
  cefalexin: ["سفالکسین آبور", "کفالکس", "سفالکسین رازک"],
  azithromycin: ["آزیتروسین", "آزیترومایسین رازک", "زاماکس"],
  paracetamol: ["استامینوفن کوداک", "تمپرا", "استامینوفن آرین"],
  ibuprofen: ["بروفن-آبور", "ایبوپروفن رازک", "آدویل"],
  diclofenac: ["ولتارن", "دیکلوفناک آبور", "دیکلوفناک رازک"],
  atorvastatin: ["لیپیتور", "آتورواستاتین رازک", "آتوریوا"],
  amlodipine: ["آملودیپین رازک", "نورواسک", "آملودین"],
  losartan: ["لوزارتان رازک", "کوزآر", "لوزار"],
  omeprazole: ["امپرازول آریو", "مپروکس", "پرولوسک"],
  famotidine: ["فاموتیدین رازک", "فاموکس", "گاسترودین"],
  metoclopramide: ["متوکلوپرامید آبور", "پلازیل", "متوکلوپرامید رازک"],
  vitaminD: ["ویتامین D3 آریو", "دی‌پلاس", "ویتامین D3 رازک"],
  iron: ["فروگرادومت", "سولفور آهن", "آهن رازک"],
  calcium: ["کلسیم ویتال", "کلسیم ساندوز", "کلسیم D3 رازک"],
  vitaminC: ["ویتامین C آبور", "سی-پلاس", "ویتامین C رازک"],
  cetirizine: ["زیرتک", "آلرجوک", "ستیریزین رازک"],
  loratadine: ["کلاریتین", "لوراتادین آریو", "آلرگوف"],
  acyclovir: ["زوویراکس", "آسیکلوویر رازک", "ویراسین"],
  pseudoephedrine: ["سودوافدرین آبور", "سودافد", "آفرین"],
  dextromethorphan: ["دکستومت", "شربت سرفه رازک", "توسکان"],
  metformin: ["گلوکوفاژ", "متفورمین رازک", "سیفورمین"],
  glibenclamide: ["داونیل", "گلی‌بن‌کلامید رازک", "گلی‌بور"],
  salbutamol: ["ونتولین", "سالمترول", "سالبوتامول رازک"],
  budesonide: ["پولمیکورت", "بودزوناید رازک", "بودنیک"],
  pedParacetamol: ["شربت استامینوفن کوداک", "تمپرا کودکان", "شربت استامینوفن آرین"],
  pedIbuprofen: ["شربت ایبوپروفن کوداک", "بروفن کودکان", "شربت ایبوپروفن رازک"],
};

let pid = 0;
export const products = [];
generics.forEach((g) => {
  const brands = brandNames[g.id] || [];
  const cat = categories.find((c) => c.id === g.categoryId);
  brands.forEach((brand) => {
    pid += 1;
    const basePrice = 18000 + ((pid * 7300) % 220000);
    const stock = (pid * 13) % 7 === 0 ? 0 : 8 + ((pid * 5) % 90);
    products.push({
      id: `p${pid}`,
      name: brand,
      generic: g.name,
      genericId: g.id,
      categoryId: g.categoryId,
      category: cat.name,
      brand,
      brandGroup: brands,
      price: Math.round(basePrice / 1000) * 1000,
      stock,
      rating: Math.round((3.6 + ((pid * 17) % 13) / 10) * 10) / 10,
      popularity: 30 + ((pid * 23) % 70),
      nearbyPercent: 40 + ((pid * 11) % 55),
      seed: pid,
      description: `${brand} حاوی ماده مؤثره ${g.name} است و در دسته ${cat.name} قرار می‌گیرد. این محصول برای درمان موارد مرتبط با این دسته دارویی کاربرد دارد و با کیفیت استاندارد تولید شده است.`,
    });
  });
});

export const popularProducts = products.filter((p) => p.popularity > 75).slice(0, 8);

export const pharmacies = [
  { id: "ph1", name: "داروخانه دکتر مهدی", area: "تهران، ولیعصر", rating: 4.8, orders: 1240, verified: true },
  { id: "ph2", name: "داروخانه سلامت", area: "تهران، شریعتی", rating: 4.6, orders: 980, verified: true },
  { id: "ph3", name: "داروخانه رفاه", area: "تهران، میرداماد", rating: 4.7, orders: 1530, verified: true },
  { id: "ph4", name: "داروخانه آریا", area: "تهران، تجریش", rating: 4.5, orders: 760, verified: true },
  { id: "ph5", name: "داروخانه نوین", area: "تهران، سعادت‌آباد", rating: 4.4, orders: 640, verified: false },
  { id: "ph6", name: "داروخانه شفا", area: "تهران، جردن", rating: 4.9, orders: 1820, verified: true },
];

export const campaigns = [
  { id: "c1", title: "تخفیف ویژه مکمل‌های زمستانه", subtitle: "تا ۲۵٪ تخفیف روی ویتامین‌ها", tag: "تا ۲۵٪ تخفیف", color: "#0d9488" },
  { id: "c2", title: "بسته پیشنهادی سرماخوردگی", subtitle: "پکیج کامل برای فصل سرما", tag: "پکیج ویژه", color: "#2563eb" },
  { id: "c3", title: "روز سلامت قلب", subtitle: "تخفیف روی محصولات قلبی", tag: "کمپین سلامت", color: "#e11d48" },
];

export const suggestionReasons = {
  frequentBuy: "داروخانه شما این محصول را زیاد خریداری کرده است",
  nearbyPopular: "در داروخانه‌های نزدیک محبوب است",
  cartTogether: "معمولاً همراه اقلام سبد فعلی خریداری می‌شود",
  popular: "محصول پرطرفدار",
  recent: "بر اساس خریدهای اخیر شما",
  reorder: "زمان سفارش مجدد فرا رسیده است",
  trending: "ترند منطقه شما",
};

export const suggestionLevels = {
  top: { label: "بسیار پیشنهادی", color: "#0d9488", bg: "#ccfbf1" },
  recommended: { label: "پیشنهادی", color: "#2563eb", bg: "#dbeafe" },
  trending: { label: "ترند اطراف شما", color: "#9333ea", bg: "#f3e8ff" },
  frequent: { label: "خرید پرتکرار", color: "#ea580c", bg: "#ffedd5" },
};

export const pharmacySuggestions = [
  { id: "s1", productId: "p1", level: "top", reasons: ["frequentBuy", "recent"], factors: { you: 88, recent: 72, local: 65, overall: 80 } },
  { id: "s2", productId: "p10", level: "recommended", reasons: ["cartTogether", "popular"], factors: { you: 60, recent: 55, local: 78, overall: 70 } },
  { id: "s3", productId: "p4", level: "trending", reasons: ["nearbyPopular", "trending"], factors: { you: 45, recent: 40, local: 92, overall: 68 } },
  { id: "s4", productId: "p7", level: "frequent", reasons: ["frequentBuy"], factors: { you: 82, recent: 60, local: 50, overall: 64 } },
  { id: "s5", productId: "p13", level: "recommended", reasons: ["recent", "popular"], factors: { you: 58, recent: 80, local: 62, overall: 75 } },
  { id: "s6", productId: "p19", level: "top", reasons: ["nearbyPopular", "cartTogether"], factors: { you: 70, recent: 65, local: 85, overall: 72 } },
];

export const boughtTogether = [
  { id: "b1", productId: "p1", with: ["p10", "p4"], reason: "cartTogether" },
  { id: "b2", productId: "p7", with: ["p13", "p19"], reason: "cartTogether" },
];

export const reorderReminders = [
  { id: "r1", productId: "p1", lastOrder: "۱۴۰۵/۰۶/۱۲", nextOrder: "۱۴۰۵/۰۷/۱۲", cycle: 30, overdue: 0, suggestedProductId: "p1", note: "این قلم معمولاً هر ۳۰ روز یک‌بار سفارش داده می‌شود" },
  { id: "r2", productId: "p4", lastOrder: "۱۴۰۵/۰۵/۲۰", nextOrder: "۱۴۰۵/۰۶/۱۹", cycle: 30, overdue: 4, suggestedProductId: "p4", note: "زمان سفارش مجدد این محصول ۴ روز پیش بوده است" },
  { id: "r3", productId: "p10", lastOrder: "۱۴۰۵/۰۶/۰۱", nextOrder: "۱۴۰۵/۰۶/۲۵", cycle: 24, overdue: 2, suggestedProductId: "p10", note: "بر اساس الگوی خرید داروخانه شما" },
  { id: "r4", productId: "p13", lastOrder: "۱۴۰۵/۰۶/۰۸", nextOrder: "۱۴۰۵/۰۷/۰۸", cycle: 30, overdue: 0, suggestedProductId: "p13", note: "این قلم معمولاً هر ۳۰ روز یک‌بار سفارش داده می‌شود" },
  { id: "r5", productId: "p7", lastOrder: "۱۴۰۵/۰۵/۲۸", nextOrder: "۱۴۰۵/۰۶/۱۲", cycle: 15, overdue: 9, suggestedProductId: "p7", note: "زمان سفارش مجدد این محصول ۹ روز پیش بوده است" },
];

export const recentPurchases = [
  { id: "rp1", productId: "p1", date: "۱۴۰۵/۰۶/۱۲", qty: 12, total: 216000 },
  { id: "rp2", productId: "p4", date: "۱۴۰۵/۰۵/۲۰", qty: 8, total: 144000 },
  { id: "rp3", productId: "p10", date: "۱۴۰۵/۰۶/۰۱", qty: 20, total: 360000 },
  { id: "rp4", productId: "p13", date: "۱۴۰۵/۰۶/۰۸", qty: 6, total: 108000 },
  { id: "rp5", productId: "p7", date: "۱۴۰۵/۰۵/۲۸", qty: 15, total: 270000 },
];

export const purchaseHistory = [
  { id: "o1", number: "ORD-1043", date: "۱۴۰۵/۰۶/۱۲", items: 4, total: 648000, status: "تحویل شده", products: ["p1", "p4", "p10", "p13"] },
  { id: "o2", number: "ORD-1038", date: "۱۴۰۵/۰۵/۲۸", items: 3, total: 432000, status: "تحویل شده", products: ["p7", "p13", "p19"] },
  { id: "o3", number: "ORD-1031", date: "۱۴۰۵/۰۵/۱۵", items: 5, total: 815000, status: "تحویل شده", products: ["p1", "p4", "p7", "p10", "p19"] },
  { id: "o4", number: "ORD-1025", date: "۱۴۰۵/۰۴/۲۹", items: 2, total: 196000, status: "تحویل شده", products: ["p4", "p13"] },
  { id: "o5", number: "ORD-1019", date: "۱۴۰۵/۰۴/۱۰", items: 6, total: 1024000, status: "تحویل شده", products: ["p1", "p4", "p7", "p10", "p13", "p19"] },
  { id: "o6", number: "ORD-1012", date: "۱۴۰۵/۰۳/۲۲", items: 3, total: 388000, status: "تحویل شده", products: ["p1", "p10", "p19"] },
];

export const nearbyTrends = [
  { id: "t1", productId: "p1", label: "محبوب در شعاع ۱ کیلومتری", percent: 72, trend: "up" },
  { id: "t2", productId: "p4", label: "۷۲٪ داروخانه‌های نزدیک این دسته را خریداری کرده‌اند", percent: 72, trend: "up" },
  { id: "t3", productId: "p10", label: "ترند منطقه شما", percent: 65, trend: "up" },
  { id: "t4", productId: "p13", label: "روند رو به رشد در محله", percent: 58, trend: "up" },
  { id: "t5", productId: "p19", label: "پرطرفدار در داروخانه‌های مشابه", percent: 81, trend: "up" },
  { id: "t6", productId: "p7", label: "افزایش خرید در منطقه", percent: 54, trend: "up" },
];

export const nearbyCategoryTrend = [
  { name: "آنتی‌بیوتیک", value: 78 },
  { name: "مسکن", value: 92 },
  { name: "ویتامین", value: 85 },
  { name: "گوارش", value: 64 },
  { name: "سرماخوردگی", value: 88 },
  { name: "قلب", value: 57 },
];

export const pharmacyStats = {
  suggestions: 6,
  reorder: 5,
  cartItems: 4,
  nearbyTrend: 12,
  recent: 5,
};

export function getProduct(id) {
  return products.find((p) => p.id === id);
}

export function getGenericAlternatives(productId) {
  const p = getProduct(productId);
  if (!p) return [];
  return products.filter((x) => x.genericId === p.genericId && x.id !== productId);
}

export function formatPrice(n) {
  return n.toLocaleString("fa-IR") + " تومان";
}

export function toFa(n) {
  return String(n).toLocaleString("fa-IR");
}