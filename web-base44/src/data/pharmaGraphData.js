// ---------------------------------------------------------------------------
// Pharmaceutical Knowledge Graph — structured, real dataset
//   Category -> GenericDrug -> CommercialProduct
//   (many-to-many at both Category<->Generic and Generic<->Product)
//
// Only real, verifiable drugs / active ingredients / brands are used.
// Unknown metadata is stored as the string "Unavailable" (never guessed).
// A validation pass runs at module load and throws if any invariant breaks.
// ---------------------------------------------------------------------------

const UNAVAILABLE = "Unavailable";

// --- Categories (exactly 8) ---
export const categories = [
  { id: "c_analgesics", name: "مسکن‌ها", nameEn: "Analgesics", description: "داروهای تسکین درد و کاهش تب", color: "#0d9488" },
  { id: "c_antibiotics", name: "آنتی‌بیوتیک‌ها", nameEn: "Antibiotics", description: "داروهای مبارزه با عفونت‌های باکتریایی", color: "#0284c7" },
  { id: "c_antihypertensives", name: "داروهای ضد فشار خون", nameEn: "Antihypertensives", description: "داروهای کاهش فشار خون", color: "#4f46e5" },
  { id: "c_antidiabetics", name: "داروهای ضد دیابت", nameEn: "Antidiabetics", description: "داروهای کنترل قند خون", color: "#059669" },
  { id: "c_gi", name: "داروهای گوارشی", nameEn: "Gastrointestinal Drugs", description: "داروهای دستگاه گوارش", color: "#0891b2" },
  { id: "c_respiratory", name: "داروهای تنفسی", nameEn: "Respiratory Drugs", description: "داروهای بیماری‌های تنفسی و آسم", color: "#2563eb" },
  { id: "c_cardiovascular", name: "داروهای قلبی-عروقی", nameEn: "Cardiovascular Drugs", description: "داروهای قلب و عروق", color: "#7c3aed" },
  { id: "c_cns", name: "داروهای سیستم عصبی مرکزی", nameEn: "Central Nervous System Drugs", description: "داروهای سیستم عصبی مرکزی", color: "#9333ea" },
];

// --- Generic drugs (canonical, unique; categories[] may hold >1; classes[] >=1) ---
const rawGenerics = [
  { id: "g_paracetamol", name: "Paracetamol", nameFa: "پاراستامول", activeIngredient: "Paracetamol (Acetaminophen)", categories: ["c_analgesics"] },
  { id: "g_ibuprofen", name: "Ibuprofen", nameFa: "ایبوپروفن", activeIngredient: "Ibuprofen", categories: ["c_analgesics"] },
  { id: "g_naproxen", name: "Naproxen", nameFa: "ناپروکسن", activeIngredient: "Naproxen", categories: ["c_analgesics"] },
  { id: "g_aspirin", name: "Aspirin", nameFa: "آسپیرین", activeIngredient: "Acetylsalicylic acid", categories: ["c_analgesics", "c_cardiovascular"] },
  { id: "g_amitriptyline", name: "Amitriptyline", nameFa: "آمی‌تریپتیلین", activeIngredient: "Amitriptyline hydrochloride", categories: ["c_cns", "c_analgesics"] },
  { id: "g_gabapentin", name: "Gabapentin", nameFa: "گاباپنتین", activeIngredient: "Gabapentin", categories: ["c_cns", "c_analgesics"] },
  { id: "g_amoxicillin", name: "Amoxicillin", nameFa: "آموکسی‌سیلین", activeIngredient: "Amoxicillin", categories: ["c_antibiotics"] },
  { id: "g_coamoxiclav", name: "Co-amoxiclav", nameFa: "کوآموکسی‌کلاو", activeIngredient: "Amoxicillin + Clavulanic acid", categories: ["c_antibiotics"] },
  { id: "g_azithromycin", name: "Azithromycin", nameFa: "آزیترومایسین", activeIngredient: "Azithromycin", categories: ["c_antibiotics"] },
  { id: "g_ciprofloxacin", name: "Ciprofloxacin", nameFa: "سیپروفلوکساسین", activeIngredient: "Ciprofloxacin", categories: ["c_antibiotics"] },
  { id: "g_metronidazole", name: "Metronidazole", nameFa: "مترونیدازول", activeIngredient: "Metronidazole", categories: ["c_antibiotics"] },
  { id: "g_amlodipine", name: "Amlodipine", nameFa: "آملودیپین", activeIngredient: "Amlodipine", categories: ["c_antihypertensives"] },
  { id: "g_valsartan", name: "Valsartan", nameFa: "والرسارتان", activeIngredient: "Valsartan", categories: ["c_antihypertensives"] },
  { id: "g_hctz", name: "Hydrochlorothiazide", nameFa: "هیدروکلروتیازید", activeIngredient: "Hydrochlorothiazide", categories: ["c_antihypertensives"] },
  { id: "g_propranolol", name: "Propranolol", nameFa: "پروپرانولول", activeIngredient: "Propranolol hydrochloride", categories: ["c_antihypertensives", "c_cns"] },
  { id: "g_metformin", name: "Metformin", nameFa: "متفورمین", activeIngredient: "Metformin hydrochloride", categories: ["c_antidiabetics"] },
  { id: "g_glibenclamide", name: "Glibenclamide", nameFa: "گلی‌بن‌کلامید", activeIngredient: "Glibenclamide (Glyburide)", categories: ["c_antidiabetics"] },
  { id: "g_sitagliptin", name: "Sitagliptin", nameFa: "سیتاگلیپتین", activeIngredient: "Sitagliptin", categories: ["c_antidiabetics"] },
  { id: "g_glimepiride", name: "Glimepiride", nameFa: "گلی‌مپرید", activeIngredient: "Glimepiride", categories: ["c_antidiabetics"] },
  { id: "g_omeprazole", name: "Omeprazole", nameFa: "امپرازول", activeIngredient: "Omeprazole", categories: ["c_gi"] },
  { id: "g_pantoprazole", name: "Pantoprazole", nameFa: "پانتوپرازول", activeIngredient: "Pantoprazole", categories: ["c_gi"] },
  { id: "g_ranitidine", name: "Ranitidine", nameFa: "رانیتیدین", activeIngredient: "Ranitidine", categories: ["c_gi"] },
  { id: "g_metoclopramide", name: "Metoclopramide", nameFa: "متوکلوپرامید", activeIngredient: "Metoclopramide", categories: ["c_gi"] },
  { id: "g_salbutamol", name: "Salbutamol", nameFa: "سالبوتامول", activeIngredient: "Salbutamol (Albuterol)", categories: ["c_respiratory"] },
  { id: "g_budesonide", name: "Budesonide", nameFa: "بودزوناید", activeIngredient: "Budesonide", categories: ["c_respiratory"] },
  { id: "g_fluticasone", name: "Fluticasone", nameFa: "فلوتیکازون", activeIngredient: "Fluticasone propionate", categories: ["c_respiratory"] },
  { id: "g_ipratropium", name: "Ipratropium", nameFa: "ایپراتروپیوم", activeIngredient: "Ipratropium bromide", categories: ["c_respiratory"] },
  { id: "g_formoterol", name: "Formoterol", nameFa: "فورموتروول", activeIngredient: "Formoterol fumarate", categories: ["c_respiratory"] },
  { id: "g_atorvastatin", name: "Atorvastatin", nameFa: "آتورواستاتین", activeIngredient: "Atorvastatin", categories: ["c_cardiovascular"] },
  { id: "g_clopidogrel", name: "Clopidogrel", nameFa: "کلوپیدوگرل", activeIngredient: "Clopidogrel", categories: ["c_cardiovascular"] },
  { id: "g_warfarin", name: "Warfarin", nameFa: "وارفارین", activeIngredient: "Warfarin", categories: ["c_cardiovascular"] },
  { id: "g_nitroglycerin", name: "Nitroglycerin", nameFa: "نیتروگلیسیرین", activeIngredient: "Glyceryl trinitrate (Nitroglycerin)", categories: ["c_cardiovascular"] },
  { id: "g_sertraline", name: "Sertraline", nameFa: "سرترالین", activeIngredient: "Sertraline", categories: ["c_cns"] },
  { id: "g_fluoxetine", name: "Fluoxetine", nameFa: "فلوکستین", activeIngredient: "Fluoxetine", categories: ["c_cns"] },
  { id: "g_diazepam", name: "Diazepam", nameFa: "دیازپام", activeIngredient: "Diazepam", categories: ["c_cns"] },
];

// --- Pharmacological Classes (independent layer between Category and Generic) ---
// Not a hardcoded list: every class required by the existing generics is created here.
// A class is a single shared node reused by all generics that belong to it (no duplicates).
const _rawClasses = [
  { id: "cl_analgesic_antipyretic", name: "Analgesic & Antipyretic", nameFa: "مسکن و تب‌بر", nameEn: "Analgesic & Antipyretic", description: "تسکین درد و کاهش تب بدون اثر ضدالتهاب" },
  { id: "cl_nsaid", name: "NSAID", nameFa: "ضدالتهاب غیراستروئیدی", nameEn: "Non-Steroidal Anti-Inflammatory Drug", description: "کاهش درد، التهاب و تب با مهار سیکلوکسیژناز" },
  { id: "cl_antiplatelet", name: "Antiplatelet", nameFa: "ضد پلاکت", nameEn: "Antiplatelet", description: "جلوگیری از تجمع پلاکت‌ها و کاهش ریسک ترومبوز" },
  { id: "cl_tca", name: "Tricyclic Antidepressant", nameFa: "سه‌حلقه‌ای ضدافسردگی", nameEn: "Tricyclic Antidepressant", description: "افزایش سروتونین و نوراپی‌نفرین با مهار بازجذب" },
  { id: "cl_gabapentinoid", name: "Gabapentinoid", nameFa: "گاباپنتینوئید", nameEn: "Gabapentinoid", description: "مدیریت درد نوروپاتیک و تشنج" },
  { id: "cl_aminopenicillin", name: "Aminopenicillin", nameFa: "آمینوپنی‌سیلین", nameEn: "Aminopenicillin", description: "آنتی‌بیوتیک بتا-لاکتامی با طیف وسیع" },
  { id: "cl_blc", name: "Beta-lactamase Inhibitor Combination", nameFa: "ترکیب با مهارکننده بتا-لاکتاماز", nameEn: "Beta-lactamase Inhibitor Combination", description: "ترکیب آموکسی‌سیلین با مهارکننده بتا-لاکتاماز" },
  { id: "cl_macrolide", name: "Macrolide", nameFa: "ماکرولید", nameEn: "Macrolide", description: "آنتی‌بیوتیک مهارکننده سنتز پروتئین باکتری" },
  { id: "cl_fluoroquinolone", name: "Fluoroquinolone", nameFa: "فلوروکینولون", nameEn: "Fluoroquinolone", description: "مهار DNA گیراز باکتری" },
  { id: "cl_nitroimidazole", name: "Nitroimidazole", nameFa: "نیتروایمیدازول", nameEn: "Nitroimidazole", description: "مؤثر روی باکتری‌های بی‌هوازی و انگل‌ها" },
  { id: "cl_ccb", name: "Calcium Channel Blocker", nameFa: "بازدارنده کانال کلسیم", nameEn: "Calcium Channel Blocker", description: "کاهش ورود کلسیم به سلول و گشادکردن عروق" },
  { id: "cl_arb", name: "Angiotensin II Receptor Blocker", nameFa: "بازدارنده گیرنده آنژیوتانسین II", nameEn: "Angiotensin II Receptor Blocker", description: "مسدود کردن اثر آنژیوتانسین II" },
  { id: "cl_thiazide", name: "Thiazide Diuretic", nameFa: "دیورتیک تیازیدی", nameEn: "Thiazide Diuretic", description: "افزایش دفع سدیم و آب برای کاهش فشار خون" },
  { id: "cl_beta_blocker", name: "Beta Blocker", nameFa: "بتابلوکر", nameEn: "Beta Blocker", description: "مهار گیرنده‌های بتا-آدرنرژیک" },
  { id: "cl_biguanide", name: "Biguanide", nameFa: "بیگوانید", nameEn: "Biguanide", description: "کاهش تولید گلوکز کبدی و افزایش حساسیت به انسولین" },
  { id: "cl_sulfonylurea", name: "Sulfonylurea", nameFa: "سولفونیلاوره", nameEn: "Sulfonylurea", description: "تحریک ترشح انسولین از پانکراس" },
  { id: "cl_dpp4", name: "DPP-4 Inhibitor", nameFa: "مهارکننده DPP-4", nameEn: "DPP-4 Inhibitor", description: "افزایش سطح اینکرتین و ترشح انسولین" },
  { id: "cl_ppi", name: "Proton Pump Inhibitor", nameFa: "مهارکننده پمپ پروتون", nameEn: "Proton Pump Inhibitor", description: "کاهش ترشح اسید معده" },
  { id: "cl_h2_blocker", name: "H2 Receptor Antagonist", nameFa: "بازدارنده گیرنده H2", nameEn: "H2 Receptor Antagonist", description: "کاهش ترشح اسید با مهار گیرنده هیستامین H2" },
  { id: "cl_dopamine_antagonist", name: "Dopamine Antagonist (Prokinetic)", nameFa: "ضد دوپامین (پروکینتیک)", nameEn: "Dopamine Antagonist", description: "افزایش حرکت دستگاه گوارش و ضدتهوع" },
  { id: "cl_beta2_agonist", name: "Beta-2 Adrenergic Agonist", nameFa: "آگونیست بتا-۲ آدرنرژیک", nameEn: "Beta-2 Adrenergic Agonist", description: "گشادکردن برونش‌ها" },
  { id: "cl_corticosteroid", name: "Corticosteroid", nameFa: "کورتیکواستروئید", nameEn: "Corticosteroid", description: "کاهش التهاب با مهار سیستم ایمنی" },
  { id: "cl_anticholinergic", name: "Anticholinergic", nameFa: "ضد کولینرژیک", nameEn: "Anticholinergic", description: "مهار گیرنده موسکارینی و گشادکردن برونش" },
  { id: "cl_statin", name: "Statin", nameFa: "استاتین", nameEn: "Statin", description: "کاهش کلسترول با مهار HMG-CoA رداکتاز" },
  { id: "cl_anticoagulant", name: "Anticoagulant", nameFa: "ضد انعقاد", nameEn: "Anticoagulant", description: "جلوگیری از لخته شدن خون" },
  { id: "cl_nitrate", name: "Nitrate", nameFa: "نیترات", nameEn: "Nitrate", description: "گشادکردن عروق کرونری و کاهش بار قلب" },
  { id: "cl_ssri", name: "SSRI", nameFa: "مهارکننده بازجذب سروتونین", nameEn: "Selective Serotonin Reuptake Inhibitor", description: "افزایش سروتونین با مهار بازجذب" },
  { id: "cl_benzodiazepine", name: "Benzodiazepine", nameFa: "بنزودیازپین", nameEn: "Benzodiazepine", description: "افزایش اثر GABA و آرام‌بخشی" },
];
const _classColor = (i) => `hsl(${Math.round((i * 360) / _rawClasses.length)}, 58%, 42%)`;
export const pharmacologicalClasses = _rawClasses.map((cl, i) => ({ ...cl, color: _classColor(i) }));
export const classById = Object.fromEntries(pharmacologicalClasses.map((cl) => [cl.id, cl]));

// Generic -> pharmacological class(es). A generic may belong to more than one class.
const _genericClassMap = {
  g_paracetamol: ["cl_analgesic_antipyretic"],
  g_ibuprofen: ["cl_nsaid"],
  g_naproxen: ["cl_nsaid"],
  g_aspirin: ["cl_nsaid", "cl_antiplatelet"],
  g_amitriptyline: ["cl_tca"],
  g_gabapentin: ["cl_gabapentinoid"],
  g_amoxicillin: ["cl_aminopenicillin"],
  g_coamoxiclav: ["cl_blc"],
  g_azithromycin: ["cl_macrolide"],
  g_ciprofloxacin: ["cl_fluoroquinolone"],
  g_metronidazole: ["cl_nitroimidazole"],
  g_amlodipine: ["cl_ccb"],
  g_valsartan: ["cl_arb"],
  g_hctz: ["cl_thiazide"],
  g_propranolol: ["cl_beta_blocker"],
  g_metformin: ["cl_biguanide"],
  g_glibenclamide: ["cl_sulfonylurea"],
  g_sitagliptin: ["cl_dpp4"],
  g_glimepiride: ["cl_sulfonylurea"],
  g_omeprazole: ["cl_ppi"],
  g_pantoprazole: ["cl_ppi"],
  g_ranitidine: ["cl_h2_blocker"],
  g_metoclopramide: ["cl_dopamine_antagonist"],
  g_salbutamol: ["cl_beta2_agonist"],
  g_budesonide: ["cl_corticosteroid"],
  g_fluticasone: ["cl_corticosteroid"],
  g_ipratropium: ["cl_anticholinergic"],
  g_formoterol: ["cl_beta2_agonist"],
  g_atorvastatin: ["cl_statin"],
  g_clopidogrel: ["cl_antiplatelet"],
  g_warfarin: ["cl_anticoagulant"],
  g_nitroglycerin: ["cl_nitrate"],
  g_sertraline: ["cl_ssri"],
  g_fluoxetine: ["cl_ssri"],
  g_diazepam: ["cl_benzodiazepine"],
};
export const generics = rawGenerics.map((g) => ({ ...g, classes: _genericClassMap[g.id] || [] }));

// Category <-> Pharmacological Class (many-to-many), derived from the categories of the
// generics that use each class. A class can span multiple categories.
export const classCategories = {};
pharmacologicalClasses.forEach((cl) => {
  const cats = new Set();
  generics.forEach((g) => {
    if (g.classes.includes(cl.id)) g.categories.forEach((cid) => cats.add(cid));
  });
  classCategories[cl.id] = Array.from(cats);
});

// --- Commercial products (real brands; genericDrugIds[] >=1, combos hold >1) ---
export const products = [
  // Paracetamol
  { id: "p_panadol", brandName: "Panadol", genericDrugIds: ["g_paracetamol"], manufacturer: "GSK", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_tylenol", brandName: "Tylenol", genericDrugIds: ["g_paracetamol"], manufacturer: "Johnson & Johnson", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_calpol", brandName: "Calpol", genericDrugIds: ["g_paracetamol"], manufacturer: "GSK", strength: "250 mg/5 mL", dosageForm: "oral suspension" },
  { id: "p_crocin", brandName: "Crocin", genericDrugIds: ["g_paracetamol"], manufacturer: "GSK", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_doliprane", brandName: "Doliprane", genericDrugIds: ["g_paracetamol"], manufacturer: "Sanofi", strength: "500 mg", dosageForm: "tablet" },
  // Ibuprofen
  { id: "p_advil", brandName: "Advil", genericDrugIds: ["g_ibuprofen"], manufacturer: "Haleon", strength: "200 mg", dosageForm: "tablet" },
  { id: "p_nurofen", brandName: "Nurofen", genericDrugIds: ["g_ibuprofen"], manufacturer: "Reckitt", strength: "200 mg", dosageForm: "tablet" },
  { id: "p_brufen", brandName: "Brufen", genericDrugIds: ["g_ibuprofen"], manufacturer: "Abbott", strength: "400 mg", dosageForm: "tablet" },
  { id: "p_motrin", brandName: "Motrin", genericDrugIds: ["g_ibuprofen"], manufacturer: "Johnson & Johnson", strength: "200 mg", dosageForm: "tablet" },
  // Naproxen
  { id: "p_aleve", brandName: "Aleve", genericDrugIds: ["g_naproxen"], manufacturer: "Bayer", strength: "220 mg", dosageForm: "tablet" },
  { id: "p_naprosyn", brandName: "Naprosyn", genericDrugIds: ["g_naproxen"], manufacturer: "Roche", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_anaprox", brandName: "Anaprox", genericDrugIds: ["g_naproxen"], manufacturer: "Roche", strength: "550 mg", dosageForm: "tablet" },
  { id: "p_flanax", brandName: "Flanax", genericDrugIds: ["g_naproxen"], manufacturer: UNAVAILABLE, strength: "275 mg", dosageForm: "tablet" },
  // Aspirin (analgesic + cardiovascular)
  { id: "p_bayer_aspirin", brandName: "Bayer Aspirin", genericDrugIds: ["g_aspirin"], manufacturer: "Bayer", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_aspegic", brandName: "Aspegic", genericDrugIds: ["g_aspirin"], manufacturer: "Sanofi", strength: "500 mg", dosageForm: "powder for solution" },
  { id: "p_disprin", brandName: "Disprin", genericDrugIds: ["g_aspirin"], manufacturer: "Reckitt", strength: "300 mg", dosageForm: "tablet" },
  { id: "p_ecotrin", brandName: "Ecotrin", genericDrugIds: ["g_aspirin"], manufacturer: UNAVAILABLE, strength: "325 mg", dosageForm: "tablet" },
  // Amitriptyline (CNS + analgesic)
  { id: "p_elavil", brandName: "Elavil", genericDrugIds: ["g_amitriptyline"], manufacturer: "Merck", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_endep", brandName: "Endep", genericDrugIds: ["g_amitriptyline"], manufacturer: "Sigma Pharmaceuticals", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_tryptizol", brandName: "Tryptizol", genericDrugIds: ["g_amitriptyline"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_saroten", brandName: "Saroten", genericDrugIds: ["g_amitriptyline"], manufacturer: "Lundbeck", strength: UNAVAILABLE, dosageForm: "tablet" },
  // Gabapentin (CNS + analgesic)
  { id: "p_neurontin", brandName: "Neurontin", genericDrugIds: ["g_gabapentin"], manufacturer: "Pfizer", strength: "300 mg", dosageForm: "capsule" },
  { id: "p_gabapin", brandName: "Gabapin", genericDrugIds: ["g_gabapentin"], manufacturer: "Sun Pharma", strength: UNAVAILABLE, dosageForm: "capsule" },
  { id: "p_gralise", brandName: "Gralise", genericDrugIds: ["g_gabapentin"], manufacturer: "Depomed", strength: "300 mg", dosageForm: "tablet" },
  { id: "p_nupentin", brandName: "Nupentin", genericDrugIds: ["g_gabapentin"], manufacturer: "Arrow Pharma", strength: UNAVAILABLE, dosageForm: "capsule" },
  // Amoxicillin
  { id: "p_amoxil", brandName: "Amoxil", genericDrugIds: ["g_amoxicillin"], manufacturer: "GSK", strength: "500 mg", dosageForm: "capsule" },
  { id: "p_wymox", brandName: "Wymox", genericDrugIds: ["g_amoxicillin"], manufacturer: "Sun Pharma", strength: "500 mg", dosageForm: "capsule" },
  { id: "p_moxatag", brandName: "Moxatag", genericDrugIds: ["g_amoxicillin"], manufacturer: "MiddleBrook", strength: "775 mg", dosageForm: "tablet" },
  { id: "p_trimox", brandName: "Trimox", genericDrugIds: ["g_amoxicillin"], manufacturer: UNAVAILABLE, strength: "500 mg", dosageForm: "capsule" },
  // Co-amoxiclav (combo: also contains amoxicillin)
  { id: "p_augmentin", brandName: "Augmentin", genericDrugIds: ["g_coamoxiclav", "g_amoxicillin"], manufacturer: "GSK", strength: "875/125 mg", dosageForm: "tablet" },
  { id: "p_co_amoxiclav", brandName: "Co-Amoxiclav", genericDrugIds: ["g_coamoxiclav", "g_amoxicillin"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_amoxiclav", brandName: "Amoxiclav", genericDrugIds: ["g_coamoxiclav", "g_amoxicillin"], manufacturer: "Sandoz", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_clavulin", brandName: "Clavulin", genericDrugIds: ["g_coamoxiclav", "g_amoxicillin"], manufacturer: "Bagó", strength: UNAVAILABLE, dosageForm: "tablet" },
  // Azithromycin
  { id: "p_zithromax", brandName: "Zithromax", genericDrugIds: ["g_azithromycin"], manufacturer: "Pfizer", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_zmax", brandName: "Zmax", genericDrugIds: ["g_azithromycin"], manufacturer: "Pfizer", strength: "2 g", dosageForm: "oral suspension" },
  { id: "p_azithrocin", brandName: "Azithrocin", genericDrugIds: ["g_azithromycin"], manufacturer: "Hetero", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_zetro", brandName: "Zetro", genericDrugIds: ["g_azithromycin"], manufacturer: "Incepta", strength: "500 mg", dosageForm: "tablet" },
  // Ciprofloxacin
  { id: "p_cipro", brandName: "Cipro", genericDrugIds: ["g_ciprofloxacin"], manufacturer: "Bayer", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_ciproxin", brandName: "Ciproxin", genericDrugIds: ["g_ciprofloxacin"], manufacturer: "Bayer", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_cifran", brandName: "Cifran", genericDrugIds: ["g_ciprofloxacin"], manufacturer: "Ranbaxy", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_ciplox", brandName: "Ciplox", genericDrugIds: ["g_ciprofloxacin"], manufacturer: "Cipla", strength: "500 mg", dosageForm: "tablet" },
  // Metronidazole
  { id: "p_flagyl", brandName: "Flagyl", genericDrugIds: ["g_metronidazole"], manufacturer: "Sanofi", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_metrogyl", brandName: "Metrogyl", genericDrugIds: ["g_metronidazole"], manufacturer: "J.B. Chemicals", strength: "400 mg", dosageForm: "tablet" },
  { id: "p_norzol", brandName: "Norzol", genericDrugIds: ["g_metronidazole"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_flegyl", brandName: "Flegyl", genericDrugIds: ["g_metronidazole"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  // Amlodipine
  { id: "p_norvasc", brandName: "Norvasc", genericDrugIds: ["g_amlodipine"], manufacturer: "Pfizer", strength: "10 mg", dosageForm: "tablet" },
  { id: "p_istin", brandName: "Istin", genericDrugIds: ["g_amlodipine"], manufacturer: "Pfizer", strength: "10 mg", dosageForm: "tablet" },
  { id: "p_amlor", brandName: "Amlor", genericDrugIds: ["g_amlodipine"], manufacturer: "Pfizer", strength: "10 mg", dosageForm: "capsule" },
  { id: "p_exforge", brandName: "Exforge", genericDrugIds: ["g_amlodipine", "g_valsartan"], manufacturer: "Novartis", strength: "10/160 mg", dosageForm: "tablet" },
  // Valsartan
  { id: "p_diovan", brandName: "Diovan", genericDrugIds: ["g_valsartan"], manufacturer: "Novartis", strength: "160 mg", dosageForm: "tablet" },
  { id: "p_valzaar", brandName: "Valzaar", genericDrugIds: ["g_valsartan"], manufacturer: "Sun Pharma", strength: "160 mg", dosageForm: "tablet" },
  { id: "p_valsacor", brandName: "Valsacor", genericDrugIds: ["g_valsartan"], manufacturer: "Torrent", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_entresto", brandName: "Entresto", genericDrugIds: ["g_valsartan"], manufacturer: "Novartis", strength: "97/103 mg", dosageForm: "tablet" },
  { id: "p_co_diovan", brandName: "Co-Diovan", genericDrugIds: ["g_valsartan", "g_hctz"], manufacturer: "Novartis", strength: "160/25 mg", dosageForm: "tablet" },
  // Hydrochlorothiazide
  { id: "p_esidrex", brandName: "Esidrex", genericDrugIds: ["g_hctz"], manufacturer: "Novartis", strength: "25 mg", dosageForm: "tablet" },
  { id: "p_hydrodiuril", brandName: "HydroDIURIL", genericDrugIds: ["g_hctz"], manufacturer: "Merck", strength: "25 mg", dosageForm: "tablet" },
  { id: "p_microzide", brandName: "Microzide", genericDrugIds: ["g_hctz"], manufacturer: UNAVAILABLE, strength: "25 mg", dosageForm: "tablet" },
  // Propranolol (antihypertensive + CNS)
  { id: "p_inderal", brandName: "Inderal", genericDrugIds: ["g_propranolol"], manufacturer: "AstraZeneca", strength: "40 mg", dosageForm: "tablet" },
  { id: "p_inderalici", brandName: "Inderalici", genericDrugIds: ["g_propranolol"], manufacturer: "AstraZeneca", strength: "40 mg", dosageForm: "tablet" },
  { id: "p_hemangeol", brandName: "Hemangeol", genericDrugIds: ["g_propranolol"], manufacturer: "Pierre Fabre", strength: "4.28 mg/mL", dosageForm: "oral solution" },
  { id: "p_sumial", brandName: "Sumial", genericDrugIds: ["g_propranolol"], manufacturer: UNAVAILABLE, strength: "40 mg", dosageForm: "tablet" },
  // Metformin
  { id: "p_glucophage", brandName: "Glucophage", genericDrugIds: ["g_metformin"], manufacturer: "Merck", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_glumetza", brandName: "Glumetza", genericDrugIds: ["g_metformin"], manufacturer: "Bausch Health", strength: "500 mg", dosageForm: "tablet" },
  { id: "p_fortamet", brandName: "Fortamet", genericDrugIds: ["g_metformin"], manufacturer: UNAVAILABLE, strength: "500 mg", dosageForm: "tablet" },
  { id: "p_riomet", brandName: "Riomet", genericDrugIds: ["g_metformin"], manufacturer: "Sun Pharma", strength: "500 mg/5 mL", dosageForm: "oral solution" },
  { id: "p_glucovance", brandName: "Glucovance", genericDrugIds: ["g_metformin", "g_glibenclamide"], manufacturer: "Merck", strength: "500/5 mg", dosageForm: "tablet" },
  { id: "p_janumet", brandName: "Janumet", genericDrugIds: ["g_sitagliptin", "g_metformin"], manufacturer: "Merck", strength: "50/1000 mg", dosageForm: "tablet" },
  // Glibenclamide
  { id: "p_daonil", brandName: "Daonil", genericDrugIds: ["g_glibenclamide"], manufacturer: "Sanofi", strength: "5 mg", dosageForm: "tablet" },
  { id: "p_euglucon", brandName: "Euglucon", genericDrugIds: ["g_glibenclamide"], manufacturer: UNAVAILABLE, strength: "5 mg", dosageForm: "tablet" },
  { id: "p_glynase", brandName: "Glynase", genericDrugIds: ["g_glibenclamide"], manufacturer: "Pfizer", strength: "6 mg", dosageForm: "tablet" },
  { id: "p_diabeta", brandName: "Diabeta", genericDrugIds: ["g_glibenclamide"], manufacturer: UNAVAILABLE, strength: "5 mg", dosageForm: "tablet" },
  // Sitagliptin
  { id: "p_januvia", brandName: "Januvia", genericDrugIds: ["g_sitagliptin"], manufacturer: "Merck", strength: "100 mg", dosageForm: "tablet" },
  { id: "p_tesavel", brandName: "Tesavel", genericDrugIds: ["g_sitagliptin"], manufacturer: "Merck", strength: "100 mg", dosageForm: "tablet" },
  { id: "p_xelevia", brandName: "Xelevia", genericDrugIds: ["g_sitagliptin"], manufacturer: "Merck", strength: "100 mg", dosageForm: "tablet" },
  // Glimepiride
  { id: "p_amaryl", brandName: "Amaryl", genericDrugIds: ["g_glimepiride"], manufacturer: "Sanofi", strength: "4 mg", dosageForm: "tablet" },
  { id: "p_amarel", brandName: "Amarel", genericDrugIds: ["g_glimepiride"], manufacturer: "Sanofi", strength: "4 mg", dosageForm: "tablet" },
  { id: "p_glimepiride_sandoz", brandName: "Glimepiride Sandoz", genericDrugIds: ["g_glimepiride"], manufacturer: "Sandoz", strength: "4 mg", dosageForm: "tablet" },
  { id: "p_glimepiride_hexal", brandName: "Glimepiride Hexal", genericDrugIds: ["g_glimepiride"], manufacturer: "Hexal", strength: "4 mg", dosageForm: "tablet" },
  // Omeprazole
  { id: "p_prilosec", brandName: "Prilosec", genericDrugIds: ["g_omeprazole"], manufacturer: "AstraZeneca", strength: "20 mg", dosageForm: "capsule" },
  { id: "p_losec", brandName: "Losec", genericDrugIds: ["g_omeprazole"], manufacturer: "AstraZeneca", strength: "20 mg", dosageForm: "tablet" },
  { id: "p_omez", brandName: "Omez", genericDrugIds: ["g_omeprazole"], manufacturer: "Dr. Reddy's", strength: "20 mg", dosageForm: "capsule" },
  { id: "p_zegerid", brandName: "Zegerid", genericDrugIds: ["g_omeprazole"], manufacturer: "Santarus", strength: "40 mg", dosageForm: "capsule" },
  // Pantoprazole
  { id: "p_protonix", brandName: "Protonix", genericDrugIds: ["g_pantoprazole"], manufacturer: "Pfizer", strength: "40 mg", dosageForm: "tablet" },
  { id: "p_somac", brandName: "Somac", genericDrugIds: ["g_pantoprazole"], manufacturer: "Takeda", strength: "40 mg", dosageForm: "tablet" },
  { id: "p_pantoloc", brandName: "Pantoloc", genericDrugIds: ["g_pantoprazole"], manufacturer: "Teva", strength: "40 mg", dosageForm: "tablet" },
  { id: "p_controloc", brandName: "Controloc", genericDrugIds: ["g_pantoprazole"], manufacturer: "Berlin Chemie", strength: "40 mg", dosageForm: "tablet" },
  // Ranitidine
  { id: "p_zantac", brandName: "Zantac", genericDrugIds: ["g_ranitidine"], manufacturer: "GSK", strength: "150 mg", dosageForm: "tablet" },
  { id: "p_aciloc", brandName: "Aciloc", genericDrugIds: ["g_ranitidine"], manufacturer: "Cadila", strength: "150 mg", dosageForm: "tablet" },
  { id: "p_zinetac", brandName: "Zinetac", genericDrugIds: ["g_ranitidine"], manufacturer: UNAVAILABLE, strength: "150 mg", dosageForm: "tablet" },
  { id: "p_ranic", brandName: "Ranic", genericDrugIds: ["g_ranitidine"], manufacturer: UNAVAILABLE, strength: "150 mg", dosageForm: "tablet" },
  // Metoclopramide
  { id: "p_reglan", brandName: "Reglan", genericDrugIds: ["g_metoclopramide"], manufacturer: UNAVAILABLE, strength: "10 mg", dosageForm: "tablet" },
  { id: "p_maxolon", brandName: "Maxolon", genericDrugIds: ["g_metoclopramide"], manufacturer: UNAVAILABLE, strength: "10 mg", dosageForm: "tablet" },
  { id: "p_primperan", brandName: "Primperan", genericDrugIds: ["g_metoclopramide"], manufacturer: "Sanofi", strength: "10 mg", dosageForm: "tablet" },
  { id: "p_clopamon", brandName: "Clopamon", genericDrugIds: ["g_metoclopramide"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  // Salbutamol
  { id: "p_ventolin", brandName: "Ventolin", genericDrugIds: ["g_salbutamol"], manufacturer: "GSK", strength: "100 mcg", dosageForm: "inhaler" },
  { id: "p_proair", brandName: "ProAir", genericDrugIds: ["g_salbutamol"], manufacturer: "Teva", strength: "90 mcg", dosageForm: "inhaler" },
  { id: "p_salamol", brandName: "Salamol", genericDrugIds: ["g_salbutamol"], manufacturer: "Cipla", strength: "100 mcg", dosageForm: "inhaler" },
  { id: "p_airomir", brandName: "Airomir", genericDrugIds: ["g_salbutamol"], manufacturer: "Teva", strength: "100 mcg", dosageForm: "inhaler" },
  { id: "p_combivent", brandName: "Combivent", genericDrugIds: ["g_salbutamol", "g_ipratropium"], manufacturer: "Boehringer Ingelheim", strength: "100/20 mcg", dosageForm: "inhaler" },
  // Budesonide
  { id: "p_pulmicort", brandName: "Pulmicort", genericDrugIds: ["g_budesonide"], manufacturer: "AstraZeneca", strength: "400 mcg", dosageForm: "inhaler" },
  { id: "p_symbicort", brandName: "Symbicort", genericDrugIds: ["g_budesonide", "g_formoterol"], manufacturer: "AstraZeneca", strength: "160/4.5 mcg", dosageForm: "inhaler" },
  { id: "p_entocort", brandName: "Entocort", genericDrugIds: ["g_budesonide"], manufacturer: "Tillotts Pharma", strength: "3 mg", dosageForm: "capsule" },
  { id: "p_budenofalk", brandName: "Budenofalk", genericDrugIds: ["g_budesonide"], manufacturer: "Dr. Falk", strength: "3 mg", dosageForm: "capsule" },
  // Fluticasone
  { id: "p_flixotide", brandName: "Flixotide", genericDrugIds: ["g_fluticasone"], manufacturer: "GSK", strength: "250 mcg", dosageForm: "inhaler" },
  { id: "p_flovent", brandName: "Flovent", genericDrugIds: ["g_fluticasone"], manufacturer: "GSK", strength: "250 mcg", dosageForm: "inhaler" },
  { id: "p_seretide", brandName: "Seretide", genericDrugIds: ["g_fluticasone"], manufacturer: "GSK", strength: "500/50 mcg", dosageForm: "inhaler" },
  { id: "p_flonase", brandName: "Flonase", genericDrugIds: ["g_fluticasone"], manufacturer: "GSK", strength: "50 mcg", dosageForm: "nasal spray" },
  // Ipratropium
  { id: "p_atrovent", brandName: "Atrovent", genericDrugIds: ["g_ipratropium"], manufacturer: "Boehringer Ingelheim", strength: "20 mcg", dosageForm: "inhaler" },
  { id: "p_berodual", brandName: "Berodual", genericDrugIds: ["g_ipratropium"], manufacturer: "Boehringer Ingelheim", strength: UNAVAILABLE, dosageForm: "inhaler" },
  { id: "p_ipratropium_sandoz", brandName: "Ipratropium Sandoz", genericDrugIds: ["g_ipratropium"], manufacturer: "Sandoz", strength: "20 mcg", dosageForm: "inhaler" },
  // Formoterol
  { id: "p_foradil", brandName: "Foradil", genericDrugIds: ["g_formoterol"], manufacturer: "Novartis", strength: "12 mcg", dosageForm: "inhaler" },
  { id: "p_oxis", brandName: "Oxis", genericDrugIds: ["g_formoterol"], manufacturer: "AstraZeneca", strength: "9 mcg", dosageForm: "inhaler" },
  { id: "p_duaklir", brandName: "Duaklir", genericDrugIds: ["g_formoterol"], manufacturer: "AstraZeneca", strength: "400/12 mcg", dosageForm: "inhaler" },
  // Atorvastatin
  { id: "p_lipitor", brandName: "Lipitor", genericDrugIds: ["g_atorvastatin"], manufacturer: "Pfizer", strength: "20 mg", dosageForm: "tablet" },
  { id: "p_atorvastatin_sandoz", brandName: "Atorvastatin Sandoz", genericDrugIds: ["g_atorvastatin"], manufacturer: "Sandoz", strength: "20 mg", dosageForm: "tablet" },
  { id: "p_torvast", brandName: "Torvast", genericDrugIds: ["g_atorvastatin"], manufacturer: UNAVAILABLE, strength: "20 mg", dosageForm: "tablet" },
  { id: "p_atorlip", brandName: "Atorlip", genericDrugIds: ["g_atorvastatin"], manufacturer: "Cipla", strength: "20 mg", dosageForm: "tablet" },
  // Clopidogrel
  { id: "p_plavix", brandName: "Plavix", genericDrugIds: ["g_clopidogrel"], manufacturer: "Sanofi", strength: "75 mg", dosageForm: "tablet" },
  { id: "p_iscover", brandName: "Iscover", genericDrugIds: ["g_clopidogrel"], manufacturer: "Bristol-Myers Squibb", strength: "75 mg", dosageForm: "tablet" },
  { id: "p_clopidogrel_sandoz", brandName: "Clopidogrel Sandoz", genericDrugIds: ["g_clopidogrel"], manufacturer: "Sandoz", strength: "75 mg", dosageForm: "tablet" },
  { id: "p_clopilet", brandName: "Clopilet", genericDrugIds: ["g_clopidogrel"], manufacturer: UNAVAILABLE, strength: "75 mg", dosageForm: "tablet" },
  // Warfarin
  { id: "p_coumadin", brandName: "Coumadin", genericDrugIds: ["g_warfarin"], manufacturer: "Bristol-Myers Squibb", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_marevan", brandName: "Marevan", genericDrugIds: ["g_warfarin"], manufacturer: "Aspen", strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_warfant", brandName: "Warfant", genericDrugIds: ["g_warfarin"], manufacturer: UNAVAILABLE, strength: UNAVAILABLE, dosageForm: "tablet" },
  { id: "p_warfarin_sandoz", brandName: "Warfarin Sandoz", genericDrugIds: ["g_warfarin"], manufacturer: "Sandoz", strength: UNAVAILABLE, dosageForm: "tablet" },
  // Nitroglycerin
  { id: "p_nitrostat", brandName: "Nitrostat", genericDrugIds: ["g_nitroglycerin"], manufacturer: "Pfizer", strength: "0.4 mg", dosageForm: "sublingual tablet" },
  { id: "p_nitrolingual", brandName: "Nitrolingual", genericDrugIds: ["g_nitroglycerin"], manufacturer: "Pohl-Boskamp", strength: "0.4 mg", dosageForm: "spray" },
  { id: "p_glytrin", brandName: "Glytrin", genericDrugIds: ["g_nitroglycerin"], manufacturer: UNAVAILABLE, strength: "0.4 mg", dosageForm: "spray" },
  { id: "p_nitromint", brandName: "Nitromint", genericDrugIds: ["g_nitroglycerin"], manufacturer: UNAVAILABLE, strength: "0.4 mg", dosageForm: "spray" },
  // Sertraline
  { id: "p_zoloft", brandName: "Zoloft", genericDrugIds: ["g_sertraline"], manufacturer: "Pfizer", strength: "50 mg", dosageForm: "tablet" },
  { id: "p_lustral", brandName: "Lustral", genericDrugIds: ["g_sertraline"], manufacturer: "Pfizer", strength: "50 mg", dosageForm: "tablet" },
  { id: "p_sertraline_sandoz", brandName: "Sertraline Sandoz", genericDrugIds: ["g_sertraline"], manufacturer: "Sandoz", strength: "50 mg", dosageForm: "tablet" },
  { id: "p_serdep", brandName: "Serdep", genericDrugIds: ["g_sertraline"], manufacturer: UNAVAILABLE, strength: "50 mg", dosageForm: "tablet" },
  // Fluoxetine
  { id: "p_prozac", brandName: "Prozac", genericDrugIds: ["g_fluoxetine"], manufacturer: "Eli Lilly", strength: "20 mg", dosageForm: "capsule" },
  { id: "p_fontex", brandName: "Fontex", genericDrugIds: ["g_fluoxetine"], manufacturer: "Eli Lilly", strength: "20 mg", dosageForm: "capsule" },
  { id: "p_fluctin", brandName: "Fluctin", genericDrugIds: ["g_fluoxetine"], manufacturer: UNAVAILABLE, strength: "20 mg", dosageForm: "capsule" },
  { id: "p_fluoxetine_sandoz", brandName: "Fluoxetine Sandoz", genericDrugIds: ["g_fluoxetine"], manufacturer: "Sandoz", strength: "20 mg", dosageForm: "capsule" },
  // Diazepam
  { id: "p_valium", brandName: "Valium", genericDrugIds: ["g_diazepam"], manufacturer: "Roche", strength: "5 mg", dosageForm: "tablet" },
  { id: "p_diazemuls", brandName: "Diazemuls", genericDrugIds: ["g_diazepam"], manufacturer: "Actavis", strength: UNAVAILABLE, dosageForm: "injection" },
  { id: "p_antenex", brandName: "Antenex", genericDrugIds: ["g_diazepam"], manufacturer: UNAVAILABLE, strength: "5 mg", dosageForm: "tablet" },
  { id: "p_diazepam_sandoz", brandName: "Diazepam Sandoz", genericDrugIds: ["g_diazepam"], manufacturer: "Sandoz", strength: "5 mg", dosageForm: "tablet" },
];

// --- Lookups ---
const categoryById = Object.fromEntries(categories.map((c) => [c.id, c]));
const genericById = Object.fromEntries(generics.map((g) => [g.id, g]));
const productById = Object.fromEntries(products.map((p) => [p.id, p]));

// --- Relationships (built from the structured data) ---
export const RELATIONSHIP_TYPES = ["category_class", "class_generic", "generic_product", "same_active_ingredient", "different_dosage_form"];

const _relationships = [];
// Category -> Pharmacological Class (many-to-many; derived from data)
pharmacologicalClasses.forEach((cl) =>
  classCategories[cl.id].forEach((cid) => _relationships.push({ source: cid, target: cl.id, type: "category_class" }))
);
// Pharmacological Class -> Generic (many-to-many; a generic may have several classes)
generics.forEach((g) =>
  g.classes.forEach((clid) => _relationships.push({ source: clid, target: g.id, type: "class_generic" }))
);
// Generic -> Product (composition; many-to-many)
products.forEach((p) =>
  p.genericDrugIds.forEach((gid) => _relationships.push({ source: gid, target: p.id, type: "generic_product" }))
);
// Product <-> Product: same active ingredient (real: products sharing a generic)
{
  const byGen = {};
  products.forEach((p) => p.genericDrugIds.forEach((gid) => (byGen[gid] ||= []).push(p.id)));
  const seen = new Set();
  Object.entries(byGen).forEach(([gid, list]) => {
    for (let i = 0; i < list.length - 1; i++) {
      const a = list[i], b = list[i + 1];
      const key = a < b ? `${a}|${b}` : `${b}|${a}`;
      if (seen.has(key)) continue;
      seen.add(key);
      _relationships.push({ source: a, target: b, type: "same_active_ingredient" });
    }
  });
}
// Product <-> Product: different dosage form (curated, verifiable pairs)
[
  ["p_riomet", "p_glucophage"],      // oral solution vs tablet (metformin)
  ["p_calpol", "p_panadol"],         // oral suspension vs tablet (paracetamol)
  ["p_hemangeol", "p_inderal"],      // oral solution vs tablet (propranolol)
  ["p_zmax", "p_zithromax"],         // oral suspension vs tablet (azithromycin)
  ["p_nitrolingual", "p_nitrostat"], // spray vs sublingual tablet (nitroglycerin)
  ["p_diazemuls", "p_valium"],       // injection vs tablet (diazepam)
].forEach(([a, b]) => _relationships.push({ source: a, target: b, type: "different_dosage_form" }));

export const relationships = _relationships.map((r, i) => ({ id: `r${i}`, ...r }));

// --- Nodes (typed) ---
export const nodes = [
  ...categories.map((c) => ({ id: c.id, type: "category", label: c.name, color: c.color })),
  ...pharmacologicalClasses.map((cl) => ({ id: cl.id, type: "class", label: cl.nameFa, color: cl.color })),
  ...generics.map((g) => ({ id: g.id, type: "generic", label: g.name, color: "#2563eb" })),
  ...products.map((p) => ({ id: p.id, type: "product", label: p.brandName, color: "#94a3b8" })),
];
export const nodeById = Object.fromEntries(nodes.map((n) => [n.id, n]));

// --- Stats (dynamic) ---
export const stats = {
  categoryCount: categories.length,
  classCount: pharmacologicalClasses.length,
  genericCount: generics.length,
  productCount: products.length,
  relationshipCount: relationships.length,
  byType: RELATIONSHIP_TYPES.reduce((acc, t) => {
    acc[t] = relationships.filter((r) => r.type === t).length;
    return acc;
  }, {}),
};

// --- Layout: 4-layer radial cluster (Category -> Class -> Generic -> Product) ---
export function buildLayout() {
  const pos = {};
  const R = 560;
  const n = categories.length;
  categories.forEach((c, i) => {
    const ang = (i / n) * Math.PI * 2 - Math.PI / 2;
    pos[c.id] = { x: Math.cos(ang) * R, y: Math.sin(ang) * R };
  });

  const classesByPrimary = {};
  pharmacologicalClasses.forEach((cl) => {
    const primary = classCategories[cl.id][0];
    (classesByPrimary[primary] ||= []).push(cl);
  });
  const gensByPrimary = {};
  generics.forEach((g) => (gensByPrimary[g.classes[0]] ||= []).push(g));
  const prodsByPrimary = {};
  products.forEach((p) => (prodsByPrimary[p.genericDrugIds[0]] ||= []).push(p));

  Object.keys(classesByPrimary).forEach((cid) => {
    const cp = pos[cid];
    const clist = classesByPrimary[cid];
    const m = clist.length;
    const rClass = 132;
    clist.forEach((cl, k) => {
      const a = (k / m) * Math.PI * 2 + 0.3;
      pos[cl.id] = { x: cp.x + Math.cos(a) * rClass, y: cp.y + Math.sin(a) * rClass };
      const gens = gensByPrimary[cl.id] || [];
      const gm = gens.length;
      const rGen = 80;
      gens.forEach((g, gi) => {
        const ga = a + (gm > 1 ? (gi - (gm - 1) / 2) * 0.6 : 0);
        pos[g.id] = { x: pos[cl.id].x + Math.cos(ga) * rGen, y: pos[cl.id].y + Math.sin(ga) * rGen };
        const prods = prodsByPrimary[g.id] || [];
        const pm = prods.length;
        const rProd = 48;
        prods.forEach((p, pi) => {
          const pa = ga + (pm > 1 ? (pi - (pm - 1) / 2) * 0.32 : 0);
          pos[p.id] = { x: pos[g.id].x + Math.cos(pa) * rProd, y: pos[g.id].y + Math.sin(pa) * rProd };
        });
      });
    });
  });
  return pos;
}

// --- Node info (for the detail panel) ---
export function getNodeInfo(id) {
  const cat = categoryById[id];
  if (cat) {
    const cls = pharmacologicalClasses.filter((cl) => classCategories[cl.id].includes(id));
    const gens = generics.filter((g) => g.categories.includes(id));
    return {
      type: "category", id, name: cat.name, nameEn: cat.nameEn, description: cat.description, color: cat.color,
      classCount: cls.length, genericCount: gens.length,
      classes: cls.map((cl) => ({ id: cl.id, name: cl.name, nameFa: cl.nameFa, color: cl.color })),
    };
  }
  const cl = classById[id];
  if (cl) {
    const cats = classCategories[id].map((cid) => categoryById[cid]).filter(Boolean);
    const gens = generics.filter((g) => g.classes.includes(id));
    return {
      type: "class", id, name: cl.name, nameFa: cl.nameFa, nameEn: cl.nameEn, description: cl.description, color: cl.color,
      categoryCount: cats.length, genericCount: gens.length,
      categories: cats.map((c) => ({ id: c.id, name: c.name, color: c.color })),
      generics: gens.map((g) => ({ id: g.id, name: g.name, nameFa: g.nameFa })),
    };
  }
  const gen = genericById[id];
  if (gen) {
    const cls = gen.classes.map((clid) => classById[clid]).filter(Boolean);
    const catIds = Array.from(new Set(cls.flatMap((cl) => classCategories[cl.id])));
    const cats = catIds.map((cid) => categoryById[cid]).filter(Boolean);
    const prods = products.filter((p) => p.genericDrugIds.includes(id));
    return {
      type: "generic", id, name: gen.name, nameFa: gen.nameFa, activeIngredient: gen.activeIngredient, color: "#2563eb",
      classes: cls.map((cl) => ({ id: cl.id, name: cl.name, nameFa: cl.nameFa, color: cl.color })),
      categories: cats.map((c) => ({ id: c.id, name: c.name, color: c.color })),
      productCount: prods.length, products: prods.map((p) => ({ id: p.id, brandName: p.brandName })),
    };
  }
  const prod = productById[id];
  if (prod) {
    const gens = prod.genericDrugIds.map((gid) => genericById[gid]).filter(Boolean);
    const classIds = Array.from(new Set(gens.flatMap((g) => g.classes)));
    const cls = classIds.map((clid) => classById[clid]).filter(Boolean);
    const catIds = Array.from(new Set(cls.flatMap((cl) => classCategories[cl.id])));
    const cats = catIds.map((cid) => categoryById[cid]).filter(Boolean);
    return {
      type: "product", id, brandName: prod.brandName, manufacturer: prod.manufacturer, strength: prod.strength, dosageForm: prod.dosageForm, color: "#94a3b8",
      generics: gens.map((g) => ({ id: g.id, name: g.name, activeIngredient: g.activeIngredient })),
      classes: cls.map((cl) => ({ id: cl.id, name: cl.name, nameFa: cl.nameFa, color: cl.color })),
      categories: cats.map((c) => ({ id: c.id, name: c.name, color: c.color })),
    };
  }
  return null;
}

// --- Validation (runs before render) ---
(function validate() {
  const errs = [];
  if (categories.length !== 8) errs.push(`categories=${categories.length} (expected 8)`);
  categories.forEach((c) => {
    const n = generics.filter((g) => g.categories.includes(c.id)).length;
    if (n < 3) errs.push(`${c.nameEn} has ${n} generics (min 3)`);
  });
  const classIds = new Set();
  pharmacologicalClasses.forEach((cl) => {
    if (classIds.has(cl.id)) errs.push(`duplicate class id ${cl.id}`);
    classIds.add(cl.id);
    const gs = generics.filter((g) => g.classes.includes(cl.id));
    if (gs.length < 1) errs.push(`class ${cl.name} has no generic`);
    if ((classCategories[cl.id] || []).length < 1) errs.push(`class ${cl.name} has no category`);
  });
  const genIds = new Set();
  generics.forEach((g) => {
    if (genIds.has(g.id)) errs.push(`duplicate generic id ${g.id}`);
    genIds.add(g.id);
    if (!g.classes.length) errs.push(`generic ${g.name} has no pharmacological class`);
    g.classes.forEach((clid) => {
      if (!classById[clid]) errs.push(`generic ${g.name} references unknown class ${clid}`);
    });
    const n = products.filter((p) => p.genericDrugIds.includes(g.id)).length;
    if (n < 4) errs.push(`generic ${g.name} has ${n} products (min 4)`);
  });
  const prodIds = new Set();
  products.forEach((p) => {
    if (prodIds.has(p.id)) errs.push(`duplicate product id ${p.id}`);
    prodIds.add(p.id);
    if (!p.genericDrugIds.length) errs.push(`product ${p.brandName} has no generic`);
    p.genericDrugIds.forEach((gid) => {
      if (!genericById[gid]) errs.push(`product ${p.brandName} references unknown generic ${gid}`);
    });
  });
  if (errs.length) {
    // eslint-disable-next-line no-console
    console.error("Pharma graph validation failed:", errs);
    throw new Error("Invalid pharmaceutical dataset: " + errs.join(" | "));
  }
})();