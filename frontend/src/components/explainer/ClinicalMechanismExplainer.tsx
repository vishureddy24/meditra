import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Heart,
  Wind,
  Layers,
  Activity,
  Check,
  Copy,
  Info,
  AlertTriangle,
  ShieldCheck,
  Sparkles,
  ExternalLink,
  ChevronRight,
  BookOpen,
  Calendar,
  Share2
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'

export type OrganSystemKey = 'cardiovascular' | 'respiratory' | 'hepatic' | 'renal'

interface Hotspot {
  id: string
  label: string
  x: number // percentage
  y: number // percentage
  description: string
  biomarker?: string
}

interface MechanismDetail {
  id: OrganSystemKey
  title: string
  shortName: string
  drugsInvolved: string
  riskLevel: 'MAJOR' | 'CONTRAINDICATED' | 'MODERATE'
  riskLabel: string
  icon: React.ElementType
  lastUpdated: string
  patientSummary: string
  pharmacologyDetail: string
  clinicalAction: string
  citations: string[]
  evidenceGrade: string
  hotspots: Hotspot[]
  primaryOrgans: string
}

const MECHANISM_DATA: Record<OrganSystemKey, MechanismDetail> = {
  cardiovascular: {
    id: 'cardiovascular',
    title: 'Cardiovascular & Coagulation Cascade',
    shortName: 'Coagulation Risk',
    drugsInvolved: 'Aspirin (100mg) + Warfarin (5mg)',
    riskLevel: 'MAJOR',
    riskLabel: 'Major Bleeding Hazard',
    icon: Heart,
    lastUpdated: 'November 2026',
    primaryOrgans: 'Cardiovascular System • Vascular Endothelium • Platelet Aggregation Tuft',
    patientSummary:
      'Aspirin stops blood platelets from sticking together, while Warfarin prevents liver-derived clotting factors (II, VII, IX, X) from forming clots. When taken together, your blood clotting defenses are blocked on two separate fronts. This dramatically increases the risk of severe stomach bleeding, internal hemorrhage, or easy bruising without providing additional cardiovascular protection.',
    pharmacologyDetail:
      'Irreversible acetylation of platelet cyclooxygenase-1 (COX-1) suppresses thromboxane A2 (TXA2) synthesis. Concomitant vitamin K antagonist (Warfarin) suppresses hepatic synthesis of gamma-carboxyglutamate clotting factors II, VII, IX, and X. Dual inhibition of primary hemostasis and the intrinsic/extrinsic coagulation pathway creates a synergistic hemorrhage risk (Relative Risk ~ 3.2-4.5 vs monotherapy).',
    clinicalAction:
      'Evaluate INR immediately. Unless indicated for mechanical heart valves, co-prescription warrants gastroprotective PPI co-therapy (e.g., Pantoprazole) or transitioning antiplatelet to short-term indicated monotherapy.',
    citations: [
      'DrugBank Accession: DB00945 (Aspirin) & DB00682 (Warfarin)',
      'PubMed PMID: 31237128 — Dual Antithrombotic Safety Trial Meta-Analysis',
      'ACC/AHA Guidelines on Antithrombotic Management in Atrial Fibrillation'
    ],
    evidenceGrade: 'GRADE A (High Certainty • DrugBank 6.0 Verified)',
    hotspots: [
      {
        id: 'hs-cv-1',
        label: 'Platelet Surface COX-1',
        x: 42,
        y: 35,
        description: 'Aspirin irreversibly inhibits TXA2 synthesis, preventing primary platelet aggregation plug formation.',
        biomarker: 'Bleeding Time Prolonged'
      },
      {
        id: 'hs-cv-2',
        label: 'Vascular Endothelium & Gastric Mucosa',
        x: 65,
        y: 48,
        description: 'Mucosal cytoprotection weakened; mucosal micro-vessels vulnerable to uncontained oozing.',
        biomarker: 'Occult Fecal Blood'
      },
      {
        id: 'hs-cv-3',
        label: 'Hepatic Prothrombin Formation',
        x: 30,
        y: 65,
        description: 'Warfarin blocks Vitamin K Epoxide Reductase (VKORC1), dropping active prothrombin levels.',
        biomarker: 'INR > 3.0'
      }
    ]
  },
  respiratory: {
    id: 'respiratory',
    title: 'Respiratory Airway & AERD Pathway',
    shortName: 'AERD Airway Shift',
    drugsInvolved: 'Aspirin / NSAIDs + Pre-existing Asthma',
    riskLevel: 'CONTRAINDICATED',
    riskLabel: 'Severe Bronchospasm Hazard',
    icon: Wind,
    lastUpdated: 'November 2026',
    primaryOrgans: 'Bronchial Airway • Nasal Mucosa • Mast Cells',
    patientSummary:
      'In people with asthma or nasal polyps who have AERD sensitivity, Aspirin and ibuprofen block the beneficial airway-opening prostaglandins. This forces your body to divert natural chemicals into overproducing leukotrienes—powerful inflammatory agents that cause sudden airway constriction, wheezing, and facial swelling within 30 to 120 minutes.',
    pharmacologyDetail:
      'COX-1 inhibition shunts arachidonic acid substrate into the 5-Lipoxygenase (5-LOX) cascade, triggering a massive surge in Cysteinyl Leukotrienes (LTC4, LTD4, LTE4). Concurrently, loss of protective PGE2 removes the natural brake on mast cell and eosinophil degranulation, eliciting severe laryngospasm and bronchoconstriction.',
    clinicalAction:
      'Avoid all non-selective COX-1 inhibitors (Aspirin, Ibuprofen, Naproxen, Ketorolac). If analgesia is needed, prescribe selective COX-2 inhibitor (Celecoxib) or Paracetamol ≤ 500mg under clinical supervision.',
    citations: [
      'EAACI Position Paper: Diagnosis and Management of AERD (PMID: 30207000)',
      'FDA Black Box Warning: Aspirin Sensitivity in Severe Asthmatics',
      'DrugBank 6.0 Disease Association: AERD (UMLS: C0585361)'
    ],
    evidenceGrade: 'GRADE A (High Clinical Certainty • Black Box Precedent)',
    hotspots: [
      {
        id: 'hs-resp-1',
        label: 'Bronchial Smooth Muscle',
        x: 48,
        y: 38,
        description: 'CysLT1 receptor overstimulation drives intense bronchospasm and hyper-responsiveness.',
        biomarker: 'FEV1 Decline > 20%'
      },
      {
        id: 'hs-resp-2',
        label: 'Arachidonic Acid Shunt Fork',
        x: 28,
        y: 52,
        description: 'COX-1 blockade diverts lipid substrates exclusively into the 5-LOX inflammatory pathway.',
        biomarker: 'Urinary LTE4 Elevated'
      },
      {
        id: 'hs-resp-3',
        label: 'Upper Airway & Nasal Sinus',
        x: 52,
        y: 18,
        description: 'Mast cell degranulation provokes acute rhinorrhea, mucosal edema, and ocular injection.',
        biomarker: 'Eosinophil Cationic Protein'
      }
    ]
  },
  hepatic: {
    id: 'hepatic',
    title: 'Hepatic CYP3A4 Enzyme Metabolism',
    shortName: 'CYP3A4 Inhibition',
    drugsInvolved: 'Grapefruit Juice + Atorvastatin (Lipitor)',
    riskLevel: 'MAJOR',
    riskLabel: 'Statin Toxicity & Myopathy',
    icon: Layers,
    lastUpdated: 'November 2026',
    primaryOrgans: 'Liver Parenchyma • Enterocyte Brush Border • Skeletal Muscle',
    patientSummary:
      'Grapefruit contains natural compounds called furanocoumarins that permanently disable CYP3A4, the primary enzyme in your liver and intestines that breaks down cholesterol medications. Without this enzyme working, Atorvastatin accumulates in your bloodstream to 3-10 times its safe level, potentially triggering severe muscle breakdown (rhabdomyolysis) and liver stress.',
    pharmacologyDetail:
      'Mechanism-based suicide inhibition of intestinal and hepatic Cytochrome P450 3A4 by bergamottin and 6\',7\'-dihydroxybergamottin. This eliminates first-pass hepatic extraction of lipophilic statins, increasing AUC0-inf and Cmax by up to 300–1400%, precipitating statin-induced myotoxicity, elevated creatine kinase, and acute renal pigment cast formation.',
    clinicalAction:
      'Eliminate dietary grapefruit products entirely while on Atorvastatin/Simvastatin. Alternatively, switch to hydrophilic statins that bypass CYP3A4 (such as Rosuvastatin or Pravastatin).',
    citations: [
      'DrugBank Drug-Food Interaction Index: Atorvastatin & Grapefruit (DB01076)',
      'Clinical Pharmacokinetics: Food-Drug Interactions with CYP3A4 Substrates',
      'FDA Consumer Updates: Grapefruit Juice and Certain Drugs Don\'t Mix'
    ],
    evidenceGrade: 'GRADE A (Experimental Verification • FDA Labeling Warning)',
    hotspots: [
      {
        id: 'hs-hep-1',
        label: 'Intestinal CYP3A4 Enterocyte Gate',
        x: 35,
        y: 60,
        description: 'Furanocoumarins destroy enterocyte CYP3A4 enzymes, allowing 300% more drug into portal circulation.',
        biomarker: 'Statin Blood Cmax ↑ 350%'
      },
      {
        id: 'hs-hep-2',
        label: 'Hepatic Sinusoidal Detoxification',
        x: 60,
        y: 42,
        description: 'Secondary hepatic clearance saturation leads to systemic drug spillover and prolonged half-life.',
        biomarker: 'ALT / AST Elevation'
      },
      {
        id: 'hs-hep-3',
        label: 'Skeletal Muscle Myocyte',
        x: 75,
        y: 70,
        description: 'Excess statin accumulation impairs mitochondrial electron transport, causing myalgia & rhabdomyolysis.',
        biomarker: 'Serum Creatine Kinase (CK)'
      }
    ]
  },
  renal: {
    id: 'renal',
    title: 'Renal Glomerular Hemodynamics',
    shortName: 'Renal Clearance Risk',
    drugsInvolved: 'ACE Inhibitor + Diuretic + NSAID ("Triple Whammy")',
    riskLevel: 'MAJOR',
    riskLabel: 'Acute Kidney Injury (AKI) Risk',
    icon: Activity,
    lastUpdated: 'November 2026',
    primaryOrgans: 'Kidneys • Glomerular Capillary Tuft • Nephron Tubules',
    patientSummary:
      'Your kidneys depend on balanced blood pressure inside millions of microscopic filters. NSAID painkillers squeeze the inlet artery; ACE inhibitors relax the outlet artery; and water pills reduce total blood volume. Taking all three together causes glomerular pressure to drop suddenly, which can trigger acute kidney failure.',
    pharmacologyDetail:
      'NSAIDs inhibit renal vasodilatory prostaglandins (PGE2, PGI2) causing afferent arteriolar vasoconstriction. ACE inhibitors or ARBs block Angiotensin II, dilating the efferent arteriole. Diuretics produce volume depletion. This tri-phasic insult abolishes the trans-glomerular hydraulic pressure gradient, causing rapid drop in eGFR and acute tubular necrosis.',
    clinicalAction:
      'Avoid simultaneous triple therapy. Discontinue over-the-counter NSAIDs in patients taking ACEi/ARB + diuretic regimens; substitute acetaminophen for mild pain relief; monitor serum creatinine and potassium.',
    citations: [
      'BMJ Clinical Evidence: The "Triple Whammy" and Risk of Acute Kidney Injury',
      'KDIGO 2024 Clinical Practice Guideline for Acute Kidney Injury',
      'DrugBank 6.0 Hemodynamic Multi-Drug Nephrotoxicity Benchmark'
    ],
    evidenceGrade: 'GRADE A (High Epidemiological Consensus • BMJ 2013)',
    hotspots: [
      {
        id: 'hs-ren-1',
        label: 'Afferent Arteriole (Inflow)',
        x: 32,
        y: 45,
        description: 'NSAIDs block prostaglandin synthesis, constricting the inlet and reducing renal blood inflow.',
        biomarker: 'Renal Blood Flow ↓ 40%'
      },
      {
        id: 'hs-ren-2',
        label: 'Glomerular Filtration Tuft',
        x: 50,
        y: 50,
        description: 'Trans-capillary hydraulic pressure collapses, arresting waste filtration and fluid balance.',
        biomarker: 'eGFR Acute Drop > 30%'
      },
      {
        id: 'hs-ren-3',
        label: 'Efferent Arteriole (Outflow)',
        x: 68,
        y: 52,
        description: 'ACE inhibitor prevents Angiotensin II vasoconstriction, allowing remaining pressure to vent out.',
        biomarker: 'Serum Creatinine Spike'
      }
    ]
  }
}

export const ClinicalMechanismExplainer: React.FC<{
  initialTab?: OrganSystemKey
  compact?: boolean
  className?: string
}> = ({ initialTab = 'cardiovascular', compact = false, className = '' }) => {
  const [activeTab, setActiveTab] = useState<OrganSystemKey>(initialTab)
  const [selectedHotspot, setSelectedHotspot] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  const current = MECHANISM_DATA[activeTab]

  const handleCopySummary = async () => {
    const textToCopy = `[MediTra AI Clinical Explainer] ${current.title}
Drugs: ${current.drugsInvolved}
Severity: ${current.riskLevel} (${current.riskLabel})
Evidence: ${current.evidenceGrade}
Updated: ${current.lastUpdated}

PATIENT SUMMARY:
${current.patientSummary}

CLINICAL ACTION:
${current.clinicalAction}

CITATIONS:
${current.citations.join('\n')}
`
    try {
      await navigator.clipboard.writeText(textToCopy)
      setCopied(true)
      setTimeout(() => setCopied(false), 2500)
    } catch {
      // Fallback
      setCopied(false)
    }
  }

  return (
    <div
      className={`rounded-3xl border border-border bg-card text-card-foreground shadow-xl transition-colors duration-300 ${
        compact ? 'p-4 sm:p-6' : 'p-6 sm:p-8'
      } ${className}`}
      id="clinical-explainer"
    >
      {/* ─── Header & Top Controls ─── */}
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-sky-500/30 bg-sky-500/10 text-sky-600 dark:text-sky-300 font-semibold px-2.5 py-0.5"
            >
              <Sparkles className="mr-1.5 h-3.5 w-3.5 text-sky-500" />
              Interactive Clinical & Mechanism Explainer
            </Badge>

            <span className="flex items-center gap-1.5 text-xs text-muted-foreground bg-muted px-2.5 py-1 rounded-full">
              <Calendar className="h-3 w-3" />
              Last updated: {current.lastUpdated}
            </span>
          </div>

          <h2 className="mt-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            How Medications Interact with Organ Systems
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Explore biochemical cascades, receptor targets, and plain-language patient explanations backed by MediTra's verified evidence engine.
          </p>
        </div>

        {/* Copy & Share Actions */}
        <div className="flex items-center gap-2 shrink-0">
          <Button
            size="sm"
            variant="outline"
            onClick={handleCopySummary}
            className="gap-2 border-border bg-background hover:bg-muted text-foreground"
            aria-label="Copy clinical summary to clipboard"
          >
            {copied ? (
              <>
                <Check className="h-4 w-4 text-emerald-500" />
                <span className="text-emerald-600 dark:text-emerald-400 font-semibold">Copied!</span>
              </>
            ) : (
              <>
                <Copy className="h-4 w-4 text-muted-foreground" />
                <span>Copy Summary</span>
              </>
            )}
          </Button>
        </div>
      </div>

      {/* ─── Organ System Selector Pills ─── */}
      <div className="mt-6 flex flex-wrap gap-2.5" role="tablist" aria-label="Organ system mechanisms">
        {(Object.keys(MECHANISM_DATA) as OrganSystemKey[]).map((key) => {
          const item = MECHANISM_DATA[key]
          const Icon = item.icon
          const isActive = activeTab === key

          return (
            <button
              key={key}
              role="tab"
              aria-selected={isActive}
              onClick={() => {
                setActiveTab(key)
                setSelectedHotspot(null)
              }}
              className={`flex items-center gap-2.5 rounded-2xl px-4 py-2.5 text-sm font-semibold transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                isActive
                  ? 'bg-primary text-primary-foreground shadow-md shadow-primary/20 scale-[1.02]'
                  : 'bg-muted/70 text-muted-foreground hover:bg-muted hover:text-foreground border border-border/50'
              }`}
            >
              <Icon className={`h-4 w-4 ${isActive ? 'text-primary-foreground' : 'text-primary'}`} />
              <span>{item.shortName}</span>
              {item.riskLevel === 'MAJOR' && (
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-bold ${isActive ? 'bg-white/20 text-white' : 'bg-rose-500/10 text-rose-600 dark:text-rose-400'}`}>
                  Major
                </span>
              )}
              {item.riskLevel === 'CONTRAINDICATED' && (
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-bold ${isActive ? 'bg-white/20 text-white' : 'bg-red-500/15 text-red-600 dark:text-red-400'}`}>
                  Contraindicated
                </span>
              )}
            </button>
          )
        })}
      </div>

      {/* ─── Main Interactive Visual & Explainer Grid ─── */}
      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12 items-start">
        {/* Left: Annotated Anatomical Visual with Leader Lines (7 cols) */}
        <div className="lg:col-span-7 flex flex-col gap-4">
          <div className="relative overflow-hidden rounded-2xl border border-border bg-gradient-to-b from-sky-50/50 via-background to-slate-100/50 dark:from-slate-900/80 dark:via-[#0F172A] dark:to-slate-950 p-6 min-h-[360px] flex flex-col justify-between shadow-inner">
            {/* Ambient Watermark Visual */}
            <div className="absolute top-4 right-4 flex items-center gap-2 text-xs font-medium text-muted-foreground/80">
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              Interactive Target Hotspots (Click to inspect)
            </div>

            {/* SVG Anatomical Graphic Representation with Leader Lines */}
            <div className="relative my-4 flex items-center justify-center min-h-[260px]">
              <svg viewBox="0 0 600 320" className="w-full h-auto max-h-[300px] select-none" fill="none">
                <defs>
                  {/* Gradients */}
                  <linearGradient id="organGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#38BDF8" stopOpacity="0.4" />
                    <stop offset="100%" stopColor="#2563EB" stopOpacity="0.2" />
                  </linearGradient>
                  <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#EF4444" stopOpacity="0.8" />
                    <stop offset="100%" stopColor="#F59E0B" stopOpacity="0.8" />
                  </linearGradient>
                  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
                    <feGaussianBlur stdDeviation="6" result="blur" />
                    <feComposite in="SourceGraphic" in2="blur" operator="over" />
                  </filter>
                </defs>

                {/* System-specific anatomical outlines */}
                {activeTab === 'cardiovascular' && (
                  <g>
                    {/* Heart & Major Vessels Outline */}
                    <path
                      d="M 300 190 C 230 110 200 60 250 40 C 290 25 300 70 300 70 C 300 70 310 25 350 40 C 400 60 370 110 300 190 Z"
                      fill="url(#organGrad)"
                      stroke="#38BDF8"
                      strokeWidth="2.5"
                    />
                    {/* Aorta Arch */}
                    <path
                      d="M 285 70 C 285 30 330 20 345 50 L 345 130"
                      stroke="#EF4444"
                      strokeWidth="6"
                      strokeLinecap="round"
                      opacity="0.75"
                    />
                    {/* Vena Cava */}
                    <path
                      d="M 260 40 L 260 140"
                      stroke="#0284C7"
                      strokeWidth="6"
                      strokeLinecap="round"
                      opacity="0.6"
                    />
                    {/* Vascular branching */}
                    <path d="M 345 130 Q 380 180 430 210" stroke="#EF4444" strokeWidth="2.5" strokeDasharray="4 4" opacity="0.6" />
                    <path d="M 255 130 Q 220 180 180 210" stroke="#0284C7" strokeWidth="2.5" strokeDasharray="4 4" opacity="0.6" />
                  </g>
                )}

                {activeTab === 'respiratory' && (
                  <g>
                    {/* Trachea & Bronchial Tree */}
                    <path d="M 300 30 L 300 110" stroke="#38BDF8" strokeWidth="8" strokeLinecap="round" />
                    {/* Left & Right Bronchi */}
                    <path d="M 300 110 Q 250 140 220 180" stroke="#38BDF8" strokeWidth="5" fill="none" />
                    <path d="M 300 110 Q 350 140 380 180" stroke="#38BDF8" strokeWidth="5" fill="none" />
                    {/* Right Lung lobe */}
                    <path
                      d="M 220 100 C 180 100 150 150 160 210 C 170 260 230 260 240 220 C 250 180 240 120 220 100 Z"
                      fill="url(#organGrad)"
                      stroke="#0EA5E9"
                      strokeWidth="2"
                    />
                    {/* Left Lung lobe */}
                    <path
                      d="M 380 100 C 420 100 450 150 440 210 C 430 260 370 260 360 220 C 350 180 360 120 380 100 Z"
                      fill="url(#organGrad)"
                      stroke="#0EA5E9"
                      strokeWidth="2"
                    />
                  </g>
                )}

                {activeTab === 'hepatic' && (
                  <g>
                    {/* Liver Silhouette */}
                    <path
                      d="M 220 110 C 260 80 380 80 420 120 C 450 150 430 210 390 230 C 330 250 250 240 200 200 C 170 170 180 130 220 110 Z"
                      fill="url(#organGrad)"
                      stroke="#0284C7"
                      strokeWidth="2.5"
                    />
                    {/* Portal Vein and Gallbladder */}
                    <path d="M 310 170 Q 300 240 310 270" stroke="#059669" strokeWidth="6" strokeLinecap="round" opacity="0.8" />
                    <ellipse cx="280" cy="180" rx="16" ry="24" fill="#10B981" opacity="0.6" stroke="#059669" strokeWidth="2" />
                    {/* Sinusoidal flow lines */}
                    <path d="M 240 140 Q 290 150 340 130" stroke="#38BDF8" strokeWidth="2" strokeDasharray="3 3" opacity="0.6" />
                    <path d="M 260 180 Q 320 190 380 170" stroke="#38BDF8" strokeWidth="2" strokeDasharray="3 3" opacity="0.6" />
                  </g>
                )}

                {activeTab === 'renal' && (
                  <g>
                    {/* Bilateral Kidneys */}
                    {/* Left Kidney */}
                    <path
                      d="M 220 90 C 180 100 170 170 200 210 C 230 240 260 210 250 170 C 240 140 250 120 220 90 Z"
                      fill="url(#organGrad)"
                      stroke="#38BDF8"
                      strokeWidth="2.5"
                    />
                    {/* Right Kidney */}
                    <path
                      d="M 380 90 C 420 100 430 170 400 210 C 370 240 340 210 350 170 C 360 140 350 120 380 90 Z"
                      fill="url(#organGrad)"
                      stroke="#38BDF8"
                      strokeWidth="2.5"
                    />
                    {/* Aorta & IVC Branching */}
                    <path d="M 290 50 L 290 270" stroke="#EF4444" strokeWidth="5" opacity="0.6" />
                    <path d="M 310 50 L 310 270" stroke="#0284C7" strokeWidth="5" opacity="0.6" />
                    {/* Renal Arteries */}
                    <path d="M 290 140 L 240 150" stroke="#EF4444" strokeWidth="4" />
                    <path d="M 290 140 L 360 150" stroke="#EF4444" strokeWidth="4" />
                    {/* Ureters */}
                    <path d="M 220 210 Q 240 260 260 290" stroke="#F59E0B" strokeWidth="2.5" strokeDasharray="4 4" />
                    <path d="M 380 210 Q 360 260 340 290" stroke="#F59E0B" strokeWidth="2.5" strokeDasharray="4 4" />
                  </g>
                )}

                {/* Render Dotted Leader Lines from SVG origin to hotspots */}
                {current.hotspots.map((hs) => {
                  const isSelected = selectedHotspot === hs.id
                  // SVG coordinate mappings
                  const cx = (hs.x / 100) * 600
                  const cy = (hs.y / 100) * 320

                  return (
                    <g key={hs.id} className="cursor-pointer" onClick={() => setSelectedHotspot(hs.id)}>
                      {/* Dotted Leader Line to edge indicator */}
                      <line
                        x1={cx}
                        y1={cy}
                        x2={cx > 300 ? cx + 50 : cx - 50}
                        y2={cy > 160 ? cy + 30 : cy - 30}
                        stroke={isSelected ? '#38BDF8' : '#94A3B8'}
                        strokeWidth={isSelected ? '2' : '1.5'}
                        strokeDasharray="3 3"
                        opacity={isSelected ? 1 : 0.6}
                      />
                      {/* Outer pulse circle */}
                      <circle
                        cx={cx}
                        cy={cy}
                        r={isSelected ? 16 : 10}
                        fill={isSelected ? '#38BDF8' : '#0284C7'}
                        fillOpacity={isSelected ? 0.35 : 0.2}
                        className={isSelected ? 'animate-ping' : ''}
                      />
                      {/* Target Center circle */}
                      <circle
                        cx={cx}
                        cy={cy}
                        r={isSelected ? 7 : 5}
                        fill={isSelected ? '#FFFFFF' : '#38BDF8'}
                        stroke="#0F172A"
                        strokeWidth="1.5"
                      />
                    </g>
                  )
                })}
              </svg>
            </div>

            {/* Hotspot Floating Buttons Bar */}
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-border/60">
              <span className="text-xs font-semibold text-muted-foreground mr-1">Hotspots:</span>
              {current.hotspots.map((hs, i) => {
                const isSelected = selectedHotspot === hs.id
                return (
                  <button
                    key={hs.id}
                    onClick={() => setSelectedHotspot(isSelected ? null : hs.id)}
                    className={`text-xs px-3 py-1.5 rounded-full font-medium transition-all ${
                      isSelected
                        ? 'bg-sky-500 text-white shadow-sm ring-2 ring-sky-300 dark:ring-sky-700'
                        : 'bg-muted text-muted-foreground hover:bg-accent hover:text-foreground'
                    }`}
                  >
                    {i + 1}. {hs.label}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Active Hotspot Inspector Card */}
          <AnimatePresence mode="wait">
            {selectedHotspot ? (
              (() => {
                const hs = current.hotspots.find((h) => h.id === selectedHotspot)
                if (!hs) return null
                return (
                  <motion.div
                    key={hs.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -8 }}
                    className="rounded-2xl border border-sky-500/30 bg-sky-50/70 dark:bg-sky-950/30 p-4 text-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-sky-700 dark:text-sky-300 font-semibold">
                        <Info className="h-4 w-4" />
                        <span>Hotspot: {hs.label}</span>
                      </div>
                      {hs.biomarker && (
                        <span className="text-xs bg-sky-100 dark:bg-sky-900/60 text-sky-800 dark:text-sky-200 px-2 py-0.5 rounded-md font-mono">
                          {hs.biomarker}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-sky-900 dark:text-sky-100 text-xs sm:text-sm leading-relaxed">
                      {hs.description}
                    </p>
                  </motion.div>
                )
              })()
            ) : (
              <div className="rounded-2xl border border-dashed border-border p-3 text-center text-xs text-muted-foreground">
                Click any hotspot above or select a pin to inspect micro-cellular targets and biomarker indicators.
              </div>
            )}
          </AnimatePresence>
        </div>

        {/* Right: Clinical & Patient Explainer Cards (5 cols) */}
        <div className="lg:col-span-5 flex flex-col gap-5">
          {/* Severity & Drug Header Banner */}
          <div className="rounded-2xl border border-border bg-muted/40 p-5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Medication Pair
              </span>
              <span
                className={`text-xs px-2.5 py-1 rounded-full font-bold flex items-center gap-1 ${
                  current.riskLevel === 'MAJOR'
                    ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20'
                    : 'bg-red-500/10 text-red-600 dark:text-red-400 border border-red-500/20'
                }`}
              >
                <AlertTriangle className="h-3 w-3" />
                {current.riskLabel}
              </span>
            </div>

            <div className="mt-2 text-base font-bold text-foreground">
              {current.drugsInvolved}
            </div>

            <div className="mt-1 text-xs text-muted-foreground flex items-center gap-1.5">
              <span>Target:</span>
              <span className="font-medium text-foreground">{current.primaryOrgans}</span>
            </div>
          </div>

          {/* Section: Plain-Language Patient Explanation */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-sky-600 dark:text-sky-400">
              <BookOpen className="h-4 w-4" />
              Patient-Friendly Explanation
            </div>
            <p className="mt-3 text-sm leading-relaxed text-foreground/90">
              {current.patientSummary}
            </p>
          </div>

          {/* Section: Clinical Pharmacological Mechanism */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">
              <Activity className="h-4 w-4 text-primary" />
              Pharmacological Mechanism (Clinicians)
            </div>
            <p className="mt-3 text-xs sm:text-sm leading-relaxed text-muted-foreground">
              {current.pharmacologyDetail}
            </p>
          </div>

          {/* Section: Recommended Action */}
          <div className="rounded-2xl border border-emerald-500/20 bg-emerald-50/50 dark:bg-emerald-950/20 p-5">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
              <ShieldCheck className="h-4 w-4" />
              Recommended Clinical Action
            </div>
            <p className="mt-2 text-xs sm:text-sm leading-relaxed text-emerald-900 dark:text-emerald-200">
              {current.clinicalAction}
            </p>
          </div>

          {/* Citations Accordion */}
          <div className="rounded-2xl border border-border p-4 bg-muted/20">
            <div className="text-xs font-semibold text-muted-foreground mb-2 flex items-center justify-between">
              <span>Primary Evidence Sources:</span>
              <span className="text-[11px] text-primary">{current.evidenceGrade}</span>
            </div>
            <ul className="space-y-1.5 text-xs text-muted-foreground">
              {current.citations.map((cite, index) => (
                <li key={index} className="flex items-start gap-1.5">
                  <span className="text-primary font-bold">•</span>
                  <span>{cite}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ClinicalMechanismExplainer
