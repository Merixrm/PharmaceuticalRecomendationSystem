// Association Rules extracted from product co-purchase / order data.
// Each rule references EXISTING product IDs (p_*) from the pharmaceutical knowledge graph.
// One rule = ONE logical rule (never split a multi-product rule into independent edges).
// antecedents: [productId, ...]  |  consequents: [productId, ...]
import { nodeById } from "@/data/pharmaGraphData";

export const RULE_NODE_COLOR = "#f59e0b";
export const RULE_ANTCEDENT_COLOR = "#d97706";
export const RULE_CONSEQUENT_COLOR = "#c2410c";

// Rules cover all four size types: single→single, single→multi, multi→single, multi→multi.
export const associationRules = [
  { id: 1, antecedents: ["p_panadol"], consequents: ["p_tylenol"], support: 0.000322, confidence: 0.899281, lift: 2308.876078 },
  { id: 2, antecedents: ["p_amoxil", "p_flagyl", "p_cipro"], consequents: ["p_augmentin", "p_zithromax", "p_clavulin"], support: 0.000302, confidence: 0.653631, lift: 1326.727778 },
  { id: 3, antecedents: ["p_norvasc", "p_diovan"], consequents: ["p_esidrex"], support: 0.0019, confidence: 0.71, lift: 9.6 },
  { id: 4, antecedents: ["p_glucophage"], consequents: ["p_januvia", "p_daonil"], support: 0.0023, confidence: 0.64, lift: 7.8 },
  { id: 5, antecedents: ["p_ventolin"], consequents: ["p_pulmicort", "p_atrovent"], support: 0.0031, confidence: 0.68, lift: 11.2 },
  { id: 6, antecedents: ["p_prilosec", "p_reglan"], consequents: ["p_zantac"], support: 0.0017, confidence: 0.74, lift: 8.9 },
  { id: 7, antecedents: ["p_panadol", "p_advil", "p_aleve"], consequents: ["p_crocin"], support: 0.0012, confidence: 0.61, lift: 5.4 },
  { id: 8, antecedents: ["p_lipitor", "p_norvasc"], consequents: ["p_diovan", "p_esidrex"], support: 0.0011, confidence: 0.66, lift: 6.7 },
  { id: 9, antecedents: ["p_glucophage", "p_amaryl"], consequents: ["p_januvia"], support: 0.0014, confidence: 0.69, lift: 8.1 },
  { id: 10, antecedents: ["p_zithromax"], consequents: ["p_flagyl", "p_cipro"], support: 0.0016, confidence: 0.55, lift: 5.2 },
  { id: 11, antecedents: ["p_panadol", "p_crocin"], consequents: ["p_calpol"], support: 0.0022, confidence: 0.77, lift: 14.3 },
  { id: 12, antecedents: ["p_augmentin"], consequents: ["p_amoxil"], support: 0.0026, confidence: 0.81, lift: 16.5 },
  { id: 13, antecedents: ["p_diovan", "p_esidrex"], consequents: ["p_norvasc", "p_lipitor"], support: 0.0008, confidence: 0.59, lift: 5.8 },
  { id: 14, antecedents: ["p_seretide"], consequents: ["p_ventolin", "p_pulmicort"], support: 0.0013, confidence: 0.62, lift: 7.1 },
];

export function filterRules(rules, f = {}) {
  const minC = f.minConfidence ?? 0;
  const minL = f.minLift ?? 0;
  const minS = f.minSupport ?? 0;
  const minSize = f.minSize ?? 1;
  const maxSize = f.maxSize ?? 99;
  return rules.filter(
    (r) =>
      r.confidence >= minC &&
      r.lift >= minL &&
      r.support >= minS &&
      r.antecedents.length >= minSize &&
      r.antecedents.length + r.consequents.length <= maxSize
  );
}

export function rulesInvolvingProduct(rules, productId) {
  return rules.filter((r) => r.antecedents.includes(productId) || r.consequents.includes(productId));
}

export function ruleMetrics(r) {
  return {
    confidencePct: (r.confidence * 100).toFixed(2),
    lift: Number(r.lift).toFixed(2),
    supportPct: (r.support * 100).toFixed(4),
  };
}

export function productLabel(id) {
  return nodeById[id]?.label || id;
}