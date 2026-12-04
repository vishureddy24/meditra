"""
Structured Pharmacy Medication Catalog for MediTra AI.
Contains rich packaging attributes for 3D procedural modeling,
4-slot structured images (Front Pack, Composition Label, Dosage Form, Safety Card),
and dispensing rules (OTC vs Prescription).
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class MedicationImageItem(BaseModel):
    type: str  # "front_pack" | "composition_label" | "dosage_unit" | "safety_card"
    url: str
    caption: str
    source: str = "DailyMed / MediTra Verified"


class MedicationCatalogItem(BaseModel):
    medication_id: str
    generic_name: str
    brand_name: str
    strength: str
    dosage_form: str  # "tablet_box" | "capsule_bottle" | "blister_strip" | "inhaler"
    category: str
    package_theme_color: str
    accent_color: str
    price_inr: float
    rxnorm_code: str
    active_ingredients: List[str] = Field(default_factory=list)
    dosage_instructions: str
    storage_instructions: str
    requires_prescription: bool
    images: List[MedicationImageItem] = Field(default_factory=list)
    clinical_precautions: List[str] = Field(default_factory=list)


# ─── Standardized Catalog Definitions ──────────────────────────────────────────

PHARMACY_CATALOG: List[MedicationCatalogItem] = [
    # ─── OTC Medications (requires_prescription == False) ─────────────────────
    MedicationCatalogItem(
        medication_id="paracetamol-500",
        generic_name="Paracetamol",
        brand_name="Dolo-500 / Crocin Advance",
        strength="500 mg",
        dosage_form="tablet_box",
        category="Analgesic & Antipyretic",
        package_theme_color="#2563EB",  # Deep Clinical Blue
        accent_color="#10B981",         # Emerald
        price_inr=32.0,
        rxnorm_code="198440",
        active_ingredients=["Paracetamol IP 500mg"],
        dosage_instructions="1 tablet every 4 to 6 hours as needed for fever or pain. Do not exceed 4000mg in 24 hours.",
        storage_instructions="Store below 30°C in a dry place protected from direct sunlight.",
        requires_prescription=False,
        clinical_precautions=[
            "Contraindicated in acute severe hepatic impairment.",
            "Avoid concomitant use with other acetaminophen-containing formulations.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/paracetamol_front.svg", caption="Front Carton Pack"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/paracetamol_label.svg", caption="Composition & Formulation"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/paracetamol_strip.svg", caption="10-Tablet Blister Strip"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/paracetamol_safety.svg", caption="MediTra Hepatic Safety Notice"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="cetirizine-10",
        generic_name="Cetirizine Hydrochloride",
        brand_name="Cetzine / Zyrtec-10",
        strength="10 mg",
        dosage_form="blister_strip",
        category="Antihistamine & Allergy Relief",
        package_theme_color="#0D9488",  # Teal
        accent_color="#F59E0B",         # Amber
        price_inr=45.0,
        rxnorm_code="20610",
        active_ingredients=["Cetirizine Dihydrochloride IP 10mg"],
        dosage_instructions="1 tablet daily in the evening with water.",
        storage_instructions="Store in a cool, dry place away from children.",
        requires_prescription=False,
        clinical_precautions=[
            "May cause mild drowsiness; use caution when driving or operating machinery.",
            "Avoid excessive alcohol consumption while taking cetirizine.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/cetirizine_front.svg", caption="Retail Box Packaging"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/cetirizine_label.svg", caption="Active Formulation Details"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/cetirizine_strip.svg", caption="10-Tablet Strip View"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/cetirizine_safety.svg", caption="Allergy & Sedation Guide"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="vitamind3-60k",
        generic_name="Cholecalciferol (Vitamin D3)",
        brand_name="Calcirol 60K / D3-Must",
        strength="60,000 IU",
        dosage_form="capsule_bottle",
        category="Vitamins & Bone Mineral Health",
        package_theme_color="#D97706",  # Golden Amber
        accent_color="#3B82F6",         # Sky Blue
        price_inr=185.0,
        rxnorm_code="316867",
        active_ingredients=["Cholecalciferol IP 60,000 IU (1.5mg) in soft gelatin"],
        dosage_instructions="1 capsule weekly with a fat-containing meal for 8 weeks, or as advised by physician.",
        storage_instructions="Store in a cool dry place protected from heat and moisture.",
        requires_prescription=False,
        clinical_precautions=[
            "Do not consume daily. High doses can cause hypercalcemia.",
            "Periodic serum 25(OH)D and calcium monitoring advised during prolonged therapy.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/vitamind3_front.svg", caption="High-Potency Vitamin D3 Bottle"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/vitamind3_label.svg", caption="Cholecalciferol 60,000 IU Specs"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/vitamind3_cap.svg", caption="Soft Gelatin Capsule"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/vitamind3_safety.svg", caption="Hypercalcemia Prevention Rules"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="ors-powder",
        generic_name="Oral Rehydration Salts (WHO Formula)",
        brand_name="Electral ORS WHO Formula",
        strength="21.8 g sachet",
        dosage_form="tablet_box",
        category="Electrolytes & Fluid Replacement",
        package_theme_color="#0284C7",  # Sky Ocean
        accent_color="#10B981",         # Green
        price_inr=22.0,
        rxnorm_code="849539",
        active_ingredients=[
            "Sodium Chloride IP 2.60g",
            "Potassium Chloride IP 1.50g",
            "Sodium Citrate Dihydrate IP 2.90g",
            "Dextrose Anhydrous IP 13.50g",
        ],
        dosage_instructions="Dissolve entire packet in 1 liter of fresh drinking water. Consume within 24 hours.",
        storage_instructions="Store in a cool, dry place. Keep sachet sealed until use.",
        requires_prescription=False,
        clinical_precautions=[
            "Use only potable drinking water for reconstitution.",
            "Do not boil the reconstituted solution.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/ors_front.svg", caption="WHO Standard Sachet Box"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/ors_label.svg", caption="Electrolyte Osmolarity Chart"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/ors_sachet.svg", caption="Individual Foil Sachet"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/ors_safety.svg", caption="Safe Hydration Guide"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="antacid-gel",
        generic_name="Magaldrate & Simethicone Suspension",
        brand_name="Gelusil MPS Liquid Gel",
        strength="200 ml suspension",
        dosage_form="capsule_bottle",
        category="Gastrointestinal & Heartburn Relief",
        package_theme_color="#EA580C",  # Warm Orange
        accent_color="#0284C7",         # Blue
        price_inr=135.0,
        rxnorm_code="241889",
        active_ingredients=["Magaldrate IP 480mg", "Simethicone IP 20mg per 5ml"],
        dosage_instructions="1 to 2 teaspoonfuls (5-10 ml) after meals and at bedtime, or when acidity occurs.",
        storage_instructions="Shake well before use. Do not freeze.",
        requires_prescription=False,
        clinical_precautions=[
            "Separate by at least 2 hours from oral antibiotics or fluoroquinolones.",
            "Not recommended for prolonged use without medical consultation.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/antacid_front.svg", caption="Antacid Liquid Bottle"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/antacid_label.svg", caption="Magaldrate/Simethicone Actives"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/antacid_dose.svg", caption="Liquid Suspension & Measuring Cap"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/antacid_safety.svg", caption="Drug Chelation Notice"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="aspirin-75-otc",
        generic_name="Aspirin (Acetylsalicylic Acid)",
        brand_name="Ecosprin 75 / Disprin Regimen",
        strength="75 mg",
        dosage_form="blister_strip",
        category="Analgesic / Cardioprotective OTC",
        package_theme_color="#B91C1C",  # Crimson Red
        accent_color="#F59E0B",         # Gold
        price_inr=15.0,
        rxnorm_code="1191",
        active_ingredients=["Acetylsalicylic Acid IP 75mg (Enteric Coated)"],
        dosage_instructions="1 tablet daily with a full glass of water, immediately after meals.",
        storage_instructions="Store below 25°C protected from moisture.",
        requires_prescription=False,
        clinical_precautions=[
            "Contraindicated in active peptic ulcer disease and bleeding diathesis.",
            "Strictly contraindicated in Aspirin-Exacerbated Respiratory Disease (AERD / Samter's Triad).",
            "Major bleeding risk when combined with oral anticoagulants (Warfarin, NOACs).",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/aspirin_front.svg", caption="Ecosprin 75 Blister Pack"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/aspirin_label.svg", caption="Enteric Coating Specifications"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/aspirin_pill.svg", caption="75mg Enteric Coated Tablet"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/aspirin_safety.svg", caption="AERD & Warfarin Bleeding Alert"),
        ],
    ),

    # ─── Prescription Medications (requires_prescription == True) ─────────────
    MedicationCatalogItem(
        medication_id="metformin-500",
        generic_name="Metformin Hydrochloride",
        brand_name="Glucophage / Glycomet 500",
        strength="500 mg",
        dosage_form="tablet_box",
        category="Endocrine & Diabetes Mellitus",
        package_theme_color="#4F46E5",  # Royal Indigo
        accent_color="#10B981",         # Emerald
        price_inr=65.0,
        rxnorm_code="860975",
        active_ingredients=["Metformin Hydrochloride IP 500mg"],
        dosage_instructions="Take 1 tablet twice daily with breakfast and dinner to minimize gastrointestinal discomfort.",
        storage_instructions="Store below 30°C. Protect from moisture.",
        requires_prescription=True,
        clinical_precautions=[
            "Monitor renal eGFR regularly. Dose reduction required if eGFR < 45 ml/min.",
            "Discontinue temporarily before iodinated contrast radiologic procedures.",
            "Avoid heavy alcohol binge consumption (lactic acidosis risk).",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/metformin_front.svg", caption="Rx Metformin 500mg Box"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/metformin_label.svg", caption="Pharmacological Composition"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/metformin_strip.svg", caption="Blister Pack of 10 Tablets"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/metformin_safety.svg", caption="Renal eGFR & Lactic Acidosis Guide"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="atorvastatin-20",
        generic_name="Atorvastatin Calcium",
        brand_name="Lipitor / Atorva 20",
        strength="20 mg",
        dosage_form="tablet_box",
        category="Cardiovascular & Lipid Management",
        package_theme_color="#1E3A8A",  # Navy Slate
        accent_color="#EC4899",         # Pink
        price_inr=145.0,
        rxnorm_code="259255",
        active_ingredients=["Atorvastatin Calcium Trihydrate IP equivalent to Atorvastatin 20mg"],
        dosage_instructions="1 tablet daily at bedtime, with or without food.",
        storage_instructions="Store at room temperature away from heat and direct light.",
        requires_prescription=True,
        clinical_precautions=[
            "Avoid grapefruit and grapefruit juice (potent CYP3A4 inhibition increases myopathy risk).",
            "Promptly report unexplained muscle aches, tenderness, or weakness.",
            "Contraindicated during pregnancy and active liver disease.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/atorvastatin_front.svg", caption="Atorva 20 Carton Pack"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/atorvastatin_label.svg", caption="Statin Formulation Chemistry"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/atorvastatin_strip.svg", caption="Film-Coated Tablet Strip"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/atorvastatin_safety.svg", caption="CYP3A4 & Grapefruit Warning Card"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="lisinopril-10",
        generic_name="Lisinopril",
        brand_name="Zestril / Listril 10",
        strength="10 mg",
        dosage_form="tablet_box",
        category="Cardiovascular & Antihypertensive",
        package_theme_color="#7C3AED",  # Violet
        accent_color="#F59E0B",         # Amber
        price_inr=95.0,
        rxnorm_code="314076",
        active_ingredients=["Lisinopril Dihydrate IP equivalent to Lisinopril 10mg"],
        dosage_instructions="1 tablet once daily in the morning at the same time every day.",
        storage_instructions="Keep container tightly closed in a cool dry place.",
        requires_prescription=True,
        clinical_precautions=[
            "Monitor serum potassium and renal function periodically (hyperkalemia risk).",
            "May cause a persistent dry, non-productive cough; report to doctor if troublesome.",
            "Strictly contraindicated in pregnancy (fetal cardiorenal toxicity).",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/lisinopril_front.svg", caption="Listril 10mg Box Packaging"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/lisinopril_label.svg", caption="ACE-Inhibitor Technical Specifications"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/lisinopril_strip.svg", caption="14-Tablet Blister Strip"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/lisinopril_safety.svg", caption="Hyperkalemia & Blood Pressure Guidance"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="amoxicillin-500",
        generic_name="Amoxicillin",
        brand_name="Amoxil / Novamox 500",
        strength="500 mg",
        dosage_form="capsule_bottle",
        category="Anti-Infective & Antibiotic",
        package_theme_color="#BE185D",  # Deep Rose
        accent_color="#3B82F6",         # Blue
        price_inr=120.0,
        rxnorm_code="723",
        active_ingredients=["Amoxicillin Trihydrate IP equivalent to Amoxicillin 500mg"],
        dosage_instructions="1 capsule every 8 hours (three times daily) for the full prescribed duration.",
        storage_instructions="Store below 25°C in a dry place. Keep out of reach of children.",
        requires_prescription=True,
        clinical_precautions=[
            "Strictly contraindicated in individuals with known penicillin or beta-lactam allergy.",
            "Complete full course as prescribed to prevent antimicrobial resistance.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/amoxicillin_front.svg", caption="Novamox 500 Antibiotic Bottle"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/amoxicillin_label.svg", caption="Amoxicillin Trihydrate Details"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/amoxicillin_cap.svg", caption="Red & Yellow Hard Gelatin Capsule"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/amoxicillin_safety.svg", caption="Penicillin Allergy Cross-Reactivity"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="warfarin-5",
        generic_name="Warfarin Sodium",
        brand_name="Coumadin / Warf 5",
        strength="5 mg",
        dosage_form="tablet_box",
        category="Cardiovascular & Oral Anticoagulant",
        package_theme_color="#991B1B",  # Dark Crimson
        accent_color="#F97316",         # Bright Orange
        price_inr=85.0,
        rxnorm_code="855333",
        active_ingredients=["Warfarin Sodium Clathrate IP 5mg"],
        dosage_instructions="Take precisely as prescribed once daily in the evening based on regular INR lab tests.",
        storage_instructions="Protect from light and moisture. Store at 20°C to 25°C.",
        requires_prescription=True,
        clinical_precautions=[
            "High alert medication: High risk of serious internal bleeding.",
            "Critical DDI with Aspirin and NSAIDs (drastically elevates hemorrhage risk).",
            "Maintain consistent dietary intake of Vitamin K (green leafy vegetables).",
            "Requires routine Prothrombin Time / INR blood monitoring.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/warfarin_front.svg", caption="High-Alert Warfarin 5mg Box"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/warfarin_label.svg", caption="Anticoagulation Monograph"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/warfarin_pill.svg", caption="Peach-Colored Scored 5mg Tablet"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/warfarin_safety.svg", caption="Major Hemorrhage & INR Alert"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="azithromycin-500",
        generic_name="Azithromycin",
        brand_name="Zithromax / Azee 500",
        strength="500 mg",
        dosage_form="blister_strip",
        category="Anti-Infective & Macrolide Antibiotic",
        package_theme_color="#047857",  # Forest Emerald
        accent_color="#6366F1",         # Indigo
        price_inr=115.0,
        rxnorm_code="18631",
        active_ingredients=["Azithromycin Dihydrate IP equivalent to Azithromycin 500mg"],
        dosage_instructions="1 tablet daily 1 hour before or 2 hours after food for 3 to 5 days.",
        storage_instructions="Store below 30°C in a dry place.",
        requires_prescription=True,
        clinical_precautions=[
            "Use caution in patients with known QT interval prolongation or cardiac arrhythmia.",
            "Report severe watery diarrhea or abdominal cramps promptly.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/azithromycin_front.svg", caption="Azee 500 3-Tablet Pack"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/azithromycin_label.svg", caption="Macrolide Chemical Formulation"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/azithromycin_strip.svg", caption="3-Tablet Blister Strip"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/azithromycin_safety.svg", caption="Cardiovascular QT Prolongation Safety"),
        ],
    ),
    MedicationCatalogItem(
        medication_id="salbutamol-inhaler",
        generic_name="Salbutamol (Albuterol) Inhaler",
        brand_name="Ventolin / Asthalin HFA Inhaler",
        strength="100 mcg per actuation",
        dosage_form="inhaler",
        category="Respiratory & Bronchodilator",
        package_theme_color="#0369A1",  # Deep Sky
        accent_color="#F43F5E",         # Bright Rose
        price_inr=190.0,
        rxnorm_code="746763",
        active_ingredients=["Salbutamol Sulphate IP 100mcg per metered dose (200 actuations)"],
        dosage_instructions="1 to 2 inhalations as needed for acute relief of bronchospasm or wheezing.",
        storage_instructions="Pressurised canister. Protect from direct sunlight and do not pierce or burn.",
        requires_prescription=True,
        clinical_precautions=[
            "Clean mouthpiece weekly with warm running water and dry thoroughly.",
            "Seek emergency care if relief does not occur within 15 minutes of 2 puffs.",
        ],
        images=[
            MedicationImageItem(type="front_pack", url="/images/pharmacy/salbutamol_front.svg", caption="Asthalin Inhaler Box & Canister"),
            MedicationImageItem(type="composition_label", url="/images/pharmacy/salbutamol_label.svg", caption="HFA Aerosol Specifications"),
            MedicationImageItem(type="dosage_unit", url="/images/pharmacy/salbutamol_actuator.svg", caption="Ergonomic Blue Actuator & Cap"),
            MedicationImageItem(type="safety_card", url="/images/pharmacy/salbutamol_safety.svg", caption="Acute Bronchospasm Emergency Action"),
        ],
    ),
]


def get_catalog_item(medication_id: str) -> Optional[MedicationCatalogItem]:
    for item in PHARMACY_CATALOG:
        if item.medication_id.lower() == medication_id.lower():
            return item
    return None
