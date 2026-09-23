// ---------------------------------------------------------------------------
// Drug Knowledge Graph — Category → Generic cluster model
//
// Parent nodes = drug categories (ضد درد، قلبی عروقی، ...).
// Child nodes  = generic drugs, each belonging to exactly one category.
// Edges:
//   - CATEGORY_GENERIC : structural membership (category → its generic), weight 1.
//   - GENERIC_GENERIC  : co-occurrence association derived from synthetic
//                        purchase transactions (support / confidence / lift).
// Nothing is random beyond the seeded transaction generator.
// ---------------------------------------------------------------------------

// --- Seeded RNG (deterministic so the demo graph is stable across reloads) ---
function mulberry32(seed) {
  return function () {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rng = mulberry32(20260916);

// --- Categories (parent hubs) ---
export const categories = [
  { id: "c1", nameFa: "ضد درد و ضد التهاب", nameEn: "Analgesics", color: "#ffccaa" },
  { id: "c2", nameFa: "مولتی ویتامین", nameEn: "Multivitamins", color: "#f5d76e" },
  { id: "c3", nameFa: "قلبی عروقی", nameEn: "Cardiovascular", color: "#59c8ff" },
  { id: "c4", nameFa: "دیابت", nameEn: "Diabetes", color: "#a379e0" },
  { id: "c5", nameFa: "کلسترول", nameEn: "Cholesterol", color: "#88c088" },
  { id: "c6", nameFa: "ضد افسردگی", nameEn: "Antidepressants", color: "#d8a8d8" },
  { id: "c7", nameFa: "آنتی هیستامین", nameEn: "Antihistamines", color: "#7bc099" },
  { id: "c8", nameFa: "داروهای گوارشی", nameEn: "GI Drugs", color: "#f0a868" },
  { id: "c9", nameFa: "آنتی بیوتیک", nameEn: "Antibiotics", color: "#a8c8e8" },
];

// --- Generics (child nodes) ---
export const generics = [
  // ضد درد
  { id: "g1", nameFa: "استامینوفن", nameEn: "Acetaminophen", categoryId: "c1" },
  { id: "g2", nameFa: "ایبوپروفن", nameEn: "Ibuprofen", categoryId: "c1" },
  { id: "g3", nameFa: "دیکلوفناک", nameEn: "Diclofenac", categoryId: "c1" },
  { id: "g4", nameFa: "ناپروکسن", nameEn: "Naproxen", categoryId: "c1" },
  { id: "g5", nameFa: "مفنامیک اسید", nameEn: "Mefenamic", categoryId: "c1" },
  // مولتی ویتامین
  { id: "g6", nameFa: "مولتی ویتامین", nameEn: "Multivitamin", categoryId: "c2" },
  { id: "g7", nameFa: "ویتامین D", nameEn: "Vitamin D", categoryId: "c2" },
  { id: "g8", nameFa: "ویتامین C", nameEn: "Vitamin C", categoryId: "c2" },
  { id: "g9", nameFa: "ب کمپلکس", nameEn: "B-Complex", categoryId: "c2" },
  { id: "g10", nameFa: "کلسیم", nameEn: "Calcium", categoryId: "c2" },
  // قلبی عروقی
  { id: "g11", nameFa: "آملودیپین", nameEn: "Amlodipine", categoryId: "c3" },
  { id: "g12", nameFa: "لوسارتان", nameEn: "Losartan", categoryId: "c3" },
  { id: "g13", nameFa: "اسپیرونولاکتون", nameEn: "Spironolactone", categoryId: "c3" },
  { id: "g14", nameFa: "هیدروکلروتیازید", nameEn: "HCTZ", categoryId: "c3" },
  { id: "g15", nameFa: "کارودیلول", nameEn: "Carvedilol", categoryId: "c3" },
  // دیابت
  { id: "g16", nameFa: "متفورمین", nameEn: "Metformin", categoryId: "c4" },
  { id: "g17", nameFa: "گلیکلازید", nameEn: "Gliclazide", categoryId: "c4" },
  { id: "g18", nameFa: "گلیمپرید", nameEn: "Glimepiride", categoryId: "c4" },
  { id: "g19", nameFa: "سیتاگلیپتین", nameEn: "Sitagliptin", categoryId: "c4" },
  // کلسترول
  { id: "g20", nameFa: "آتورواستاتین", nameEn: "Atorvastatin", categoryId: "c5" },
  { id: "g21", nameFa: "روزوواستاتین", nameEn: "Rosuvastatin", categoryId: "c5" },
  { id: "g22", nameFa: "فنوفیبرات", nameEn: "Fenofibrate", categoryId: "c5" },
  { id: "g23", nameFa: "ازتیمایب", nameEn: "Ezetimibe", categoryId: "c5" },
  // ضد افسردگی
  { id: "g24", nameFa: "سرترالین", nameEn: "Sertraline", categoryId: "c6" },
  { id: "g25", nameFa: "اسیتالوپرام", nameEn: "Escitalopram", categoryId: "c6" },
  { id: "g26", nameFa: "فلوکستین", nameEn: "Fluoxetine", categoryId: "c6" },
  { id: "g27", nameFa: "آمی‌تریپتیلین", nameEn: "Amitriptyline", categoryId: "c6" },
  // آنتی هیستامین
  { id: "g28", nameFa: "ستیریزین", nameEn: "Cetirizine", categoryId: "c7" },
  { id: "g29", nameFa: "لوراتادین", nameEn: "Loratadine", categoryId: "c7" },
  { id: "g30", nameFa: "فکوفنادین", nameEn: "Fexofenadine", categoryId: "c7" },
  { id: "g31", nameFa: "کلرفنیرامین", nameEn: "Chlorpheniramine", categoryId: "c7" },
  // گوارشی
  { id: "g32", nameFa: "امپرازول", nameEn: "Omeprazole", categoryId: "c8" },
  { id: "g33", nameFa: "پانتوپرازول", nameEn: "Pantoprazole", categoryId: "c8" },
  { id: "g34", nameFa: "رانیتیدین", nameEn: "Ranitidine", categoryId: "c8" },
  { id: "g35", nameFa: "متوکلوپرامید", nameEn: "Metoclopramide", categoryId: "c8" },
  { id: "g36", nameFa: "لوپرامید", nameEn: "Loperamide", categoryId: "c8" },
  // آنتی بیوتیک
  { id: "g37", nameFa: "آموکسی‌سیلین", nameEn: "Amoxicillin", categoryId: "c9" },
  { id: "g38", nameFa: "آموکسی‌سیلین-کلاولانات", nameEn: "Amox-Clav", categoryId: "c9" },
  { id: "g39", nameFa: "سیپروفلوکساسین", nameEn: "Ciprofloxacin", categoryId: "c9" },
  { id: "g40", nameFa: "آزیترومایسین", nameEn: "Azithromycin", categoryId: "c9" },
  { id: "g41", nameFa: "سفالکسین", nameEn: "Cephalexin", categoryId: "c9" },
];

// --- Lookups ---
const categoryById = Object.fromEntries(categories.map((c) => [c.id, c]));
const genericById = Object.fromEntries(generics.map((g) => [g.id, g]));
const genericsByCategory = {};
generics.forEach((g) => (genericsByCategory[g.categoryId] ||= []).push(g));
const genericCountByCategory = {};
categories.forEach((c) => (genericCountByCategory[c.id] = (genericsByCategory[c.id] || []).length));

// --- Per-generic popularity (drives how often a generic is picked in a tx) ---
const genericPop = {
  g1: 1.0, g2: 0.92, g3: 0.8, g4: 0.4, g5: 0.5,
  g6: 0.85, g7: 0.9, g8: 0.7, g9: 0.55, g10: 0.5,
  g11: 0.85, g12: 0.82, g13: 0.5, g14: 0.6, g15: 0.45,
  g16: 0.95, g17: 0.6, g18: 0.55, g19: 0.5,
  g20: 0.85, g21: 0.7, g22: 0.4, g23: 0.35,
  g24: 0.7, g25: 0.65, g26: 0.6, g27: 0.45,
  g28: 0.8, g29: 0.65, g30: 0.5, g31: 0.4,
  g32: 0.85, g33: 0.7, g34: 0.5, g35: 0.4, g36: 0.35,
  g37: 0.95, g38: 0.8, g39: 0.6, g40: 0.65, g41: 0.5,
};
const categoryPop = {
  c1: 0.9, c2: 0.95, c3: 0.85, c4: 0.8, c5: 0.7,
  c6: 0.6, c7: 0.65, c8: 0.75, c9: 0.85,
};
// Which categories tend to be co-purchased (drives realistic co-occurrence).
const categoryAffinity = {
  c1: ["c8", "c9", "c2", "c7"],
  c2: ["c3", "c4", "c1", "c6"],
  c3: ["c4", "c5", "c2"],
  c4: ["c3", "c5", "c2"],
  c5: ["c3", "c4", "c2"],
  c6: ["c2", "c1", "c7"],
  c7: ["c1", "c9", "c2", "c6"],
  c8: ["c1", "c9", "c2"],
  c9: ["c1", "c8", "c7"],
};

// --- Helpers ---
function pickWeighted(items, weightFn) {
  const weights = items.map(weightFn);
  const total = weights.reduce((a, b) => a + b, 0);
  let x = rng() * total;
  for (let i = 0; i < items.length; i++) {
    x -= weights[i];
    if (x <= 0) return items[i];
  }
  return items[items.length - 1];
}
function strengthLabel(w) {
  return w >= 0.75 ? "Strong" : w >= 0.5 ? "Medium" : "Weak";
}
const faStrength = { Strong: "قوی", Medium: "متوسط", Weak: "ضعیف" };

// --- 1. Synthetic purchase transactions ---
const NUM_PHARMACIES = 16;
const NUM_TRANSACTIONS = 900;
const categoryIds = categories.map((c) => c.id);

function pickGeneric(catId) {
  const list = genericsByCategory[catId] || [];
  return pickWeighted(list, (g) => genericPop[g.id] || 0.4);
}

const transactions = (() => {
  const txs = [];
  for (let t = 0; t < NUM_TRANSACTIONS; t++) {
    const pharm = Math.floor(rng() * NUM_PHARMACIES);
    const primaryCat = pickWeighted(categoryIds, (id) => categoryPop[id]);
    const picked = new Set();
    const items = [];
    const add = (g) => {
      if (g && !picked.has(g.id)) {
        picked.add(g.id);
        items.push(g.id);
      }
    };
    add(pickGeneric(primaryCat));
    const aff = categoryAffinity[primaryCat] || [];
    if (aff.length && rng() < 0.82) {
      const secCat = pickWeighted(aff, (id) => categoryPop[id]);
      add(pickGeneric(secCat));
      const aff2 = categoryAffinity[secCat] || [];
      if (aff2.length && rng() < 0.5) {
        const thirdCat = pickWeighted(aff2, (id) => categoryPop[id]);
        add(pickGeneric(thirdCat));
      }
    }
    if (rng() < 0.12) add(pickGeneric(pickWeighted(categoryIds, (id) => categoryPop[id])));
    txs.push({ pharm, items });
  }
  return txs;
})();

// --- 2. Generic statistics: support / confidence / lift / pharmacy coverage ---
const T = transactions.length;
const genericCount = {};
generics.forEach((g) => (genericCount[g.id] = 0));
const coCount = {};
const coPharms = {};
transactions.forEach((tx) => {
  const ids = tx.items;
  ids.forEach((id) => genericCount[id]++);
  for (let i = 0; i < ids.length; i++) {
    for (let j = i + 1; j < ids.length; j++) {
      const a = ids[i];
      const b = ids[j];
      const key = a < b ? `${a}|${b}` : `${b}|${a}`;
      coCount[key] = (coCount[key] || 0) + 1;
      if (!coPharms[key]) coPharms[key] = new Set();
      coPharms[key].add(tx.pharm);
    }
  }
});

// --- 3. Candidate co-occurrence pairs (after minimum support) ---
const MIN_SUPPORT = 0.012;
const LIFT_CAP = 5;
const candidates = [];
Object.entries(coCount).forEach(([key, count]) => {
  const [a, b] = key.split("|");
  const support = count / T;
  if (support < MIN_SUPPORT) return;
  const confAB = count / genericCount[a];
  const confBA = count / genericCount[b];
  const bidir = (confAB + confBA) / 2;
  const lift = support / ((genericCount[a] / T) * (genericCount[b] / T));
  candidates.push({
    a, b, key,
    support, confAB, confBA, bidir, lift,
    interaction_count: count,
    pharmacy_coverage: coPharms[key].size / NUM_PHARMACIES,
  });
});

// --- 4. Normalize + association strength + final weight ---
const maxSup = Math.max(...candidates.map((c) => c.support), 1e-9);
const maxBidir = Math.max(...candidates.map((c) => c.bidir), 1e-9);
candidates.forEach((c) => {
  const nSup = c.support / maxSup;
  const nBidir = c.bidir / maxBidir;
  const nLift = Math.min(c.lift, LIFT_CAP) / LIFT_CAP;
  const association_strength = 0.4 * nSup + 0.35 * nBidir + 0.25 * nLift;
  const final = Math.min(1, 0.85 * association_strength + 0.15 * c.pharmacy_coverage);
  c.association_strength = association_strength;
  c.weight = final;
});

// --- 5. Generic <-> Generic co-occurrence edges (weight >= 0.25) ---
const MIN_WEIGHT = 0.25;
const coOccurrenceEdges = candidates
  .filter((c) => c.weight >= MIN_WEIGHT)
  .map((c) => ({
    id: `gg-${c.a}-${c.b}`,
    source: c.a,
    target: c.b,
    type: "GENERIC_GENERIC",
    weight: +c.weight.toFixed(3),
    strength: strengthLabel(c.weight),
    strengthFa: faStrength[strengthLabel(c.weight)],
    support: +c.support.toFixed(3),
    confidence: +c.confAB.toFixed(3),
    reverse_confidence: +c.confBA.toFixed(3),
    lift: +c.lift.toFixed(2),
    pharmacy_coverage: +c.pharmacy_coverage.toFixed(2),
    interaction_count: c.interaction_count,
    association_strength: +c.association_strength.toFixed(3),
    sameCategory: genericById[c.a]?.categoryId === genericById[c.b]?.categoryId,
  }));

// --- 6. Category -> Generic structural membership edges ---
const structuralEdges = generics.map((g) => ({
  id: `cg-${g.categoryId}-${g.id}`,
  source: g.categoryId,
  target: g.id,
  type: "CATEGORY_GENERIC",
  weight: 1.0,
  direct: true,
  strength: null,
  strengthFa: null,
  support: null,
  confidence: null,
  reverse_confidence: null,
  lift: null,
  pharmacy_coverage: null,
  interaction_count: null,
}));

export const edges = [...structuralEdges, ...coOccurrenceEdges];

// --- Node / edge lookups (for the UI) ---
export function nodeLabel(id) {
  const c = categoryById[id];
  if (c) {
    return { kind: "category", id, name: c.nameFa, nameEn: c.nameEn, color: c.color, count: genericCountByCategory[id] };
  }
  const g = genericById[id];
  if (g) {
    const c = categoryById[g.categoryId];
    return { kind: "generic", id, name: g.nameFa, nameEn: g.nameEn, categoryId: g.categoryId, category: c?.nameFa, color: c?.color };
  }
  return null;
}
export const edgeById = Object.fromEntries(edges.map((e) => [e.id, e]));
export const nodeConnections = {};
edges.forEach((e) => {
  (nodeConnections[e.source] ||= new Set()).add(e.id);
  (nodeConnections[e.target] ||= new Set()).add(e.id);
});

// --- Stats ---
export const graphStats = {
  categoryCount: categories.length,
  genericCount: generics.length,
  structuralEdges: structuralEdges.length,
  coOccurrenceEdges: coOccurrenceEdges.length,
  totalEdges: edges.length,
  transactions: T,
  pharmacies: NUM_PHARMACIES,
  strongCount: coOccurrenceEdges.filter((e) => e.strength === "Strong").length,
  mediumCount: coOccurrenceEdges.filter((e) => e.strength === "Medium").length,
  weakCount: coOccurrenceEdges.filter((e) => e.strength === "Weak").length,
};