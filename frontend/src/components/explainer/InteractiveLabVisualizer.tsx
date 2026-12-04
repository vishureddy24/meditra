import React, { useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Heart,
  Activity,
  ShieldCheck,
  AlertTriangle,
  Info,
  Copy,
  Check,
  TrendingUp,
  Droplets,
  Zap,
  SlidersHorizontal,
  Compass,
  FlaskConical,
} from 'lucide-react'
import type { LabResult } from '@/types/health'

export type VisualizerMode = 'hematology' | 'cardiovascular' | 'metabolic'

export interface LabBiomarker {
  id: string
  name: string
  category: VisualizerMode
  anatomicalSite: string
  value: number | string
  unit: string
  referenceRange: string
  status: 'optimal' | 'normal' | 'borderline' | 'elevated' | 'low'
  hotspot: { x: number; y: number } // Percentage on SVG canvas (0-100)
  leaderLine: {
    targetX: number
    targetY: number
    cardX: number
    cardY: number
    bendDirection?: 'left' | 'right'
  }
  organSystem: string
  patientExplanation: string
  clinicalSignificance: string
  actionAdvice: string
}

export interface InteractiveLabVisualizerProps {
  initialMode?: VisualizerMode
  labResults?: LabResult[]
  patientData?: {
    glucose?: number | null
    cholesterol?: number | null
    hemoglobin?: number | null
    bloodPressure?: string | null
    heartRate?: number | null
    wbc?: number | null
    rbc?: number | null
    platelets?: number | null
    creatinine?: number | null
  }
  reportTitle?: string
  reportDate?: string
  compact?: boolean
  className?: string
}

const mapStatus = (rawStatus?: string): LabBiomarker['status'] => {
  switch ((rawStatus || '').toLowerCase()) {
    case 'critical':
    case 'high':
      return 'elevated'
    case 'low':
      return 'low'
    case 'normal':
      return 'optimal'
    default:
      return 'normal'
  }
}

export const InteractiveLabVisualizer: React.FC<InteractiveLabVisualizerProps> = ({
  initialMode = 'hematology',
  labResults = [],
  patientData,
  reportTitle,
  compact = false,
  className = '',
}) => {
  const [activeMode, setActiveMode] = useState<VisualizerMode>(initialMode)
  const [selectedBiomarkerId, setSelectedBiomarkerId] = useState<string>('')
  const [showLeaderLines, setShowLeaderLines] = useState<boolean>(true)
  const [statusFilter, setStatusFilter] = useState<'all' | 'flagged'>('all')
  const [copiedId, setCopiedId] = useState<string | null>(null)

  const BIOMARKERS: LabBiomarker[] = useMemo(() => {
    const byName = new Map<string, LabResult>()
    for (const item of labResults || []) {
      byName.set(item.name.toLowerCase(), item)
    }

    const pickLab = (...candidates: string[]): LabResult | undefined => {
      for (const c of candidates) {
        const hit = byName.get(c.toLowerCase())
        if (hit) return hit
      }
      return undefined
    }

    const items: LabBiomarker[] = []

    // === 1. HEMATOLOGY (CBC) — Strictly from actual measured report labs ===
    const hbLab = pickLab('Hemoglobin (Hb)', 'Hemoglobin')
    const hbVal = hbLab?.latest_value ?? patientData?.hemoglobin ?? null
    if (hbVal !== null && hbVal !== undefined) {
      items.push({
        id: 'hemoglobin',
        name: 'Hemoglobin (Hb)',
        category: 'hematology',
        anatomicalSite: 'Erythrocyte Heme Complex',
        value: hbVal,
        unit: hbLab?.unit || 'g/dL',
        referenceRange: hbLab ? `${hbLab.normal_min} – ${hbLab.normal_max} ${hbLab.unit}` : '12.0 – 17.5 g/dL',
        status: hbLab ? mapStatus(hbLab.status) : hbVal < 12 ? 'low' : hbVal > 17.5 ? 'elevated' : 'optimal',
        hotspot: { x: 38, y: 32 },
        leaderLine: { targetX: 38, targetY: 32, cardX: 16, cardY: 22, bendDirection: 'left' },
        organSystem: 'Erythrocytes • Red Blood Cells',
        patientExplanation:
          'Hemoglobin is the iron-rich protein inside red blood cells that transports oxygen from your lungs to vital organs and myocardium.',
        clinicalSignificance:
          'Measures systemic oxygen-carrying capacity. Reduced levels indicate anemia; elevated values suggest hemoconcentration or erythrocytosis.',
        actionAdvice:
          hbVal < 12
            ? 'Discuss below-reference hemoglobin with your physician to evaluate iron stores or occult blood loss.'
            : 'Maintain balanced nutrition and hydration as advised by your doctor.',
      })
    }

    const rbcLab = pickLab('Red Blood Cells (RBC)', 'RBC')
    const rbcVal = rbcLab?.latest_value ?? patientData?.rbc ?? null
    if (rbcVal !== null && rbcVal !== undefined) {
      items.push({
        id: 'rbc_count',
        name: 'Red Blood Cell Count',
        category: 'hematology',
        anatomicalSite: 'Biconcave Erythrocyte Pool',
        value: rbcVal,
        unit: rbcLab?.unit || 'M/µL',
        referenceRange: rbcLab ? `${rbcLab.normal_min} – ${rbcLab.normal_max} ${rbcLab.unit}` : '4.2 – 5.9 M/µL',
        status: rbcLab ? mapStatus(rbcLab.status) : rbcVal < 4.2 ? 'low' : rbcVal > 5.9 ? 'elevated' : 'optimal',
        hotspot: { x: 52, y: 24 },
        leaderLine: { targetX: 52, targetY: 24, cardX: 82, cardY: 20, bendDirection: 'right' },
        organSystem: 'Bone Marrow Hematopoiesis',
        patientExplanation:
          'Circulating red blood cells carry oxygen-bound hemoglobin through capillary beds to tissues.',
        clinicalSignificance:
          'Quantifies red blood cell mass produced under erythropoietin stimulation.',
        actionAdvice: 'Review complete blood count trends alongside hemoglobin during follow-up.',
      })
    }

    const wbcLab = pickLab('White Blood Cells (WBC)', 'WBC')
    const wbcVal = wbcLab?.latest_value ?? patientData?.wbc ?? null
    if (wbcVal !== null && wbcVal !== undefined) {
      items.push({
        id: 'wbc_count',
        name: 'White Blood Cells (WBC)',
        category: 'hematology',
        anatomicalSite: 'Leukocyte Defense Capsule',
        value: wbcVal,
        unit: wbcLab?.unit || 'K/µL',
        referenceRange: wbcLab ? `${wbcLab.normal_min} – ${wbcLab.normal_max} ${wbcLab.unit}` : '4.0 – 11.0 K/µL',
        status: wbcLab ? mapStatus(wbcLab.status) : wbcVal < 4 ? 'low' : wbcVal > 11 ? 'elevated' : 'optimal',
        hotspot: { x: 48, y: 68 },
        leaderLine: { targetX: 48, targetY: 68, cardX: 16, cardY: 72, bendDirection: 'left' },
        organSystem: 'Immune Surveillance & Defense',
        patientExplanation:
          'White blood cells defend against pathogens and respond to tissue inflammation.',
        clinicalSignificance:
          'Elevation may occur with infection or acute physiological stress; low counts indicate leukopenia.',
        actionAdvice: 'Correlate leukocyte count with symptoms and clinician review.',
      })
    }

    const pltLab = pickLab('Platelets')
    const pltVal = pltLab?.latest_value ?? patientData?.platelets ?? null
    if (pltVal !== null && pltVal !== undefined) {
      items.push({
        id: 'platelets',
        name: 'Platelets (Thrombocytes)',
        category: 'hematology',
        anatomicalSite: 'Microvascular Clotting Plug',
        value: pltVal,
        unit: pltLab?.unit || 'K/µL',
        referenceRange: pltLab ? `${pltLab.normal_min} – ${pltLab.normal_max} ${pltLab.unit}` : '150 – 450 K/µL',
        status: pltLab ? mapStatus(pltLab.status) : pltVal < 150 ? 'low' : pltVal > 450 ? 'elevated' : 'optimal',
        hotspot: { x: 62, y: 44 },
        leaderLine: { targetX: 62, targetY: 44, cardX: 82, cardY: 48, bendDirection: 'right' },
        organSystem: 'Hemostatic Coagulation',
        patientExplanation:
          'Platelets aggregate at vascular injury sites to initiate primary hemostasis.',
        clinicalSignificance:
          'Relevant to both bleeding threshold (< 100 K/µL) and antiplatelet monitoring.',
        actionAdvice: 'Verify platelet stability if receiving dual antiplatelet therapy.',
      })
    }

    // === 2. CARDIOVASCULAR & BIOMARKER TELEMETRY ===
    const tropLab = pickLab('Troponin I')
    if (tropLab) {
      items.push({
        id: 'troponin_i',
        name: 'Cardiac Troponin I',
        category: 'cardiovascular',
        anatomicalSite: 'Left Ventricular Myocardium',
        value: tropLab.latest_value,
        unit: tropLab.unit,
        referenceRange: `< ${tropLab.normal_max} ${tropLab.unit}`,
        status: mapStatus(tropLab.status),
        hotspot: { x: 48, y: 55 },
        leaderLine: { targetX: 48, targetY: 55, cardX: 18, cardY: 22, bendDirection: 'left' },
        organSystem: 'Myocardial Sarcomere Integrity',
        patientExplanation:
          'Troponin I is a structural cardiac muscle protein released into the bloodstream when heart muscle cells experience ischemia or acute injury.',
        clinicalSignificance:
          'Gold-standard high-specificity biomarker for acute myocardial injury / STEMI diagnosis and infarct sizing.',
        actionAdvice:
          tropLab.latest_value > tropLab.normal_max
            ? 'Critically elevated above reference range (< 0.04 ng/mL); requires urgent cardiology correlation and serial troponin trend tracking.'
            : 'Within normal myocardial reference range.',
      })
    }

    const ckmbLab = pickLab('CK-MB')
    if (ckmbLab) {
      items.push({
        id: 'ck_mb',
        name: 'CK-MB Isoenzyme',
        category: 'cardiovascular',
        anatomicalSite: 'Coronary Perfusion Territory',
        value: ckmbLab.latest_value,
        unit: ckmbLab.unit,
        referenceRange: `${ckmbLab.normal_min} – ${ckmbLab.normal_max} ${ckmbLab.unit}`,
        status: mapStatus(ckmbLab.status),
        hotspot: { x: 44, y: 46 },
        leaderLine: { targetX: 44, targetY: 46, cardX: 18, cardY: 49, bendDirection: 'left' },
        organSystem: 'Myocardial Enzymatic Marker',
        patientExplanation:
          'CK-MB is a heart-muscle-enriched form of creatine kinase that rises rapidly after acute myocardial injury and declines over 48–72 hours.',
        clinicalSignificance:
          'Useful alongside Troponin I to time acute myocardial infarction onset and detect early re-infarction.',
        actionAdvice:
          ckmbLab.latest_value > ckmbLab.normal_max
            ? 'Significantly elevated above 0–5 ng/mL; track downward resolution with cardiologist follow-up.'
            : 'Within normal cardiac reference limits.',
      })
    }

    const bnpLab = pickLab('BNP')
    if (bnpLab) {
      items.push({
        id: 'bnp',
        name: 'B-Type Natriuretic Peptide (BNP)',
        category: 'cardiovascular',
        anatomicalSite: 'Ventricular Wall Tension Receptors',
        value: bnpLab.latest_value,
        unit: bnpLab.unit,
        referenceRange: `< ${bnpLab.normal_max} ${bnpLab.unit}`,
        status: mapStatus(bnpLab.status),
        hotspot: { x: 54, y: 63 },
        leaderLine: { targetX: 54, targetY: 63, cardX: 18, cardY: 77, bendDirection: 'left' },
        organSystem: 'Ventricular Hemodynamics & Fluid Stress',
        patientExplanation:
          'BNP is secreted by heart ventricles when stretched by elevated filling pressure or fluid volume.',
        clinicalSignificance:
          'Quantifies ventricular wall stress and post-MI hemodynamic strain risk.',
        actionAdvice:
          bnpLab.latest_value > bnpLab.normal_max
            ? 'Elevated BNP indicates ventricular strain; maintain sodium restriction and cardiology follow-up.'
            : 'Normal ventricular pressure biomarker.',
      })
    }

    const lvefLab = pickLab('Left Ventricular Ejection Fraction (LVEF)', 'LVEF')
    if (lvefLab) {
      items.push({
        id: 'lvef',
        name: 'Ejection Fraction (LVEF)',
        category: 'cardiovascular',
        anatomicalSite: 'Left Ventricle Pumping Chamber',
        value: lvefLab.latest_value,
        unit: lvefLab.unit,
        referenceRange: `${lvefLab.normal_min} – ${lvefLab.normal_max}%`,
        status: lvefLab.latest_value < 50 ? 'low' : mapStatus(lvefLab.status),
        hotspot: { x: 52, y: 50 },
        leaderLine: { targetX: 52, targetY: 50, cardX: 82, cardY: 77, bendDirection: 'right' },
        organSystem: 'Echocardiographic Systolic Pump Function',
        patientExplanation:
          'Ejection fraction measures the percentage of blood pumped out of your heart’s main chamber (left ventricle) with each heartbeat.',
        clinicalSignificance:
          'LVEF < 50% indicates mildly reduced systolic function (post-MI regional wall motion hypokinesia). Guides beta-blocker & remodeling therapy.',
        actionAdvice:
          lvefLab.latest_value < 55
            ? 'Adhere strictly to cardioprotective medications (beta-blocker/statin/antiplatelet) and repeat echocardiogram as scheduled.'
            : 'Preserved left ventricular systolic pumping function.',
      })
    }

    const sysBpLab = pickLab('Systolic Blood Pressure')
    const diaBpLab = pickLab('Diastolic Blood Pressure')
    const bpDisplay =
      sysBpLab && diaBpLab
        ? `${Math.round(sysBpLab.latest_value)} / ${Math.round(diaBpLab.latest_value)}`
        : patientData?.bloodPressure || null
    if (bpDisplay) {
      const sysNum = sysBpLab?.latest_value ?? parseInt(bpDisplay.split('/')[0] || '0', 10)
      items.push({
        id: 'blood_pressure',
        name: 'Arterial Blood Pressure',
        category: 'cardiovascular',
        anatomicalSite: 'Aortic Arch & Systemic Arteries',
        value: bpDisplay,
        unit: 'mmHg',
        referenceRange: '< 120 / 80 mmHg',
        status: sysNum >= 140 ? 'elevated' : sysNum >= 120 ? 'borderline' : 'optimal',
        hotspot: { x: 52, y: 31 },
        leaderLine: { targetX: 52, targetY: 31, cardX: 82, cardY: 22, bendDirection: 'right' },
        organSystem: 'Myocardial Afterload & Vascular Tone',
        patientExplanation:
          'Measures the peak systolic contraction pressure and resting diastolic pressure exerted against your arterial walls.',
        clinicalSignificance:
          'Elevated blood pressure increases cardiac afterload and myocardial oxygen demand.',
        actionAdvice:
          sysNum >= 130
            ? 'Track resting home blood pressure logs daily and review antihypertensive/beta-blocker response with your physician.'
            : 'Blood pressure is within target physiological range.',
      })
    }

    const hrLab = pickLab('Heart Rate')
    const hrVal = hrLab?.latest_value ?? patientData?.heartRate ?? null
    if (hrVal !== null && hrVal !== undefined) {
      items.push({
        id: 'heart_rate',
        name: 'Resting Heart Rate',
        category: 'cardiovascular',
        anatomicalSite: 'Sinoatrial (SA) Cardiac Node',
        value: hrVal,
        unit: hrLab?.unit || 'bpm',
        referenceRange: '60 – 100 bpm',
        status: hrVal < 60 ? 'low' : hrVal > 100 ? 'elevated' : 'optimal',
        hotspot: { x: 46, y: 39 },
        leaderLine: { targetX: 46, targetY: 39, cardX: 82, cardY: 44, bendDirection: 'right' },
        organSystem: 'Cardiac Autonomic Rhythm',
        patientExplanation:
          'Counts beats per minute paced by your sinoatrial node.',
        clinicalSignificance:
          'Tachycardia (> 100 bpm) increases myocardial oxygen consumption during acute cardiac events.',
        actionAdvice: 'Continue rate control monitoring per prescribed beta-blocker plan.',
      })
    }

    const spo2Lab = pickLab('Oxygen Saturation (SpO2)')
    if (spo2Lab) {
      items.push({
        id: 'spo2',
        name: 'Oxygen Saturation (SpO2)',
        category: 'cardiovascular',
        anatomicalSite: 'Pulmonary Alveolar-Capillary Bed',
        value: spo2Lab.latest_value,
        unit: spo2Lab.unit,
        referenceRange: '95 – 100 %',
        status: spo2Lab.latest_value < 95 ? 'low' : 'optimal',
        hotspot: { x: 58, y: 39 },
        leaderLine: { targetX: 58, targetY: 39, cardX: 82, cardY: 60, bendDirection: 'right' },
        organSystem: 'Cardiopulmonary Oxygenation',
        patientExplanation:
          'Percentage of hemoglobin sites in arterial blood saturated with oxygen.',
        clinicalSignificance:
          'Mildly reduced SpO2 (< 95%) warrants respiratory & cardiopulmonary monitoring.',
        actionAdvice: 'Seek urgent evaluation if SpO2 drops below 92% or shortness of breath recurs.',
      })
    }

    const cholLab = pickLab('Total Cholesterol')
    const cholVal = cholLab?.latest_value ?? patientData?.cholesterol ?? null
    if (cholVal !== null && cholVal !== undefined) {
      items.push({
        id: 'total_cholesterol',
        name: 'Total Serum Cholesterol',
        category: 'cardiovascular',
        anatomicalSite: 'Coronary Vascular Endothelium',
        value: cholVal,
        unit: cholLab?.unit || 'mg/dL',
        referenceRange: '< 200 mg/dL',
        status: cholVal > 200 ? 'elevated' : 'optimal',
        hotspot: { x: 50, y: 52 },
        leaderLine: { targetX: 50, targetY: 52, cardX: 82, cardY: 68, bendDirection: 'right' },
        organSystem: 'Lipid Transport & Plaque Risk',
        patientExplanation:
          'Measures total circulating cholesterol lipoproteins across HDL and LDL fractions.',
        clinicalSignificance:
          'Primary lipid risk factor for coronary atherosclerosis.',
        actionAdvice: 'Maintain lipid-lowering therapy and repeat lipid profile at physician-advised intervals.',
      })
    }

    // === 3. METABOLIC & RENAL ===
    const gluLab = pickLab('Fasting Blood Glucose')
    const gluVal = gluLab?.latest_value ?? patientData?.glucose ?? null
    if (gluVal !== null && gluVal !== undefined) {
      items.push({
        id: 'fasting_glucose',
        name: 'Fasting Plasma Glucose',
        category: 'metabolic',
        anatomicalSite: 'Pancreatic Beta Cells & Hepatic Glycogen',
        value: gluVal,
        unit: gluLab?.unit || 'mg/dL',
        referenceRange: '70 – 100 mg/dL',
        status: gluVal > 125 ? 'elevated' : gluVal > 100 ? 'borderline' : 'optimal',
        hotspot: { x: 48, y: 42 },
        leaderLine: { targetX: 48, targetY: 42, cardX: 82, cardY: 35, bendDirection: 'right' },
        organSystem: 'Endocrine Pancreas & Glycemic Regulation',
        patientExplanation:
          'Glucose is circulating blood sugar regulated by pancreatic insulin release.',
        clinicalSignificance:
          'Elevated fasting glucose (> 100 mg/dL) warrants HbA1c correlation and metabolic follow-up.',
        actionAdvice: 'Limit refined sugars and discuss repeat fasting glucose with your doctor.',
      })
    }

    const crLab = pickLab('Serum Creatinine')
    const crVal = crLab?.latest_value ?? patientData?.creatinine ?? null
    if (crVal !== null && crVal !== undefined) {
      items.push({
        id: 'serum_creatinine',
        name: 'Serum Creatinine',
        category: 'metabolic',
        anatomicalSite: 'Renal Glomerular Filtration Tufts',
        value: crVal,
        unit: crLab?.unit || 'mg/dL',
        referenceRange: '0.7 – 1.3 mg/dL',
        status: mapStatus(crLab?.status),
        hotspot: { x: 54, y: 65 },
        leaderLine: { targetX: 54, targetY: 65, cardX: 18, cardY: 62, bendDirection: 'left' },
        organSystem: 'Renal Nephron Filtration',
        patientExplanation:
          'Natural muscle metabolic byproduct filtered exclusively by kidney glomeruli.',
        clinicalSignificance:
          'Key indicator of renal clearance and safe medication dosing.',
        actionAdvice: 'Maintain hydration and verify renal labs before adjusting nephro-cleared drugs.',
      })
    }

    const tempLab = pickLab('Body Temperature')
    if (tempLab) {
      items.push({
        id: 'body_temp',
        name: 'Body Temperature',
        category: 'metabolic',
        anatomicalSite: 'Hypothalamic Thermoregulatory Core',
        value: tempLab.latest_value,
        unit: tempLab.unit,
        referenceRange: `${tempLab.normal_min} – ${tempLab.normal_max} °C`,
        status: mapStatus(tempLab.status),
        hotspot: { x: 48, y: 28 },
        leaderLine: { targetX: 48, targetY: 28, cardX: 18, cardY: 30, bendDirection: 'left' },
        organSystem: 'Systemic Metabolic Thermoregulation',
        patientExplanation: 'Core systemic body temperature recorded during clinical exam.',
        clinicalSignificance: 'Normal temperature helps rule out concurrent febrile illness.',
        actionAdvice: 'Report fever (> 38.0°C) or chills during recovery.',
      })
    }

    const rrLab = pickLab('Respiratory Rate')
    if (rrLab) {
      items.push({
        id: 'respiratory_rate',
        name: 'Respiratory Rate',
        category: 'metabolic',
        anatomicalSite: 'Thoracic Respiratory Drive',
        value: rrLab.latest_value,
        unit: rrLab.unit,
        referenceRange: `${rrLab.normal_min} – ${rrLab.normal_max} breaths/min`,
        status: mapStatus(rrLab.status),
        hotspot: { x: 52, y: 46 },
        leaderLine: { targetX: 52, targetY: 46, cardX: 82, cardY: 56, bendDirection: 'right' },
        organSystem: 'Pulmonary Ventilation & Acid-Base Balance',
        patientExplanation: 'Breaths taken per minute reflecting respiratory demand and oxygenation drive.',
        clinicalSignificance:
          rrLab.latest_value > 20
            ? 'Tachypnea (> 20 breaths/min) can accompany acute pain, anxiety, or cardiopulmonary stress.'
            : 'Normal unlabored resting breathing rate.',
        actionAdvice: 'Seek prompt care if rapid breathing or chest tightness persists at rest.',
      })
    }

    return items
  }, [labResults, patientData])

  const countsByMode = useMemo(() => {
    const counts: Record<VisualizerMode, number> = { hematology: 0, cardiovascular: 0, metabolic: 0 }
    for (const b of BIOMARKERS) counts[b.category] += 1
    return counts
  }, [BIOMARKERS])

  // Auto-select the mode that actually has real user report data
  useEffect(() => {
    if (BIOMARKERS.length === 0) return
    if (countsByMode[activeMode] === 0) {
      const nextMode: VisualizerMode =
        countsByMode.cardiovascular > 0
          ? 'cardiovascular'
          : countsByMode.metabolic > 0
            ? 'metabolic'
            : 'hematology'
      setActiveMode(nextMode)
    }
  }, [BIOMARKERS.length, countsByMode.cardiovascular, countsByMode.metabolic, countsByMode.hematology, activeMode])

  const activeBiomarkers = BIOMARKERS.filter((b) => {
    if (b.category !== activeMode) return false
    if (statusFilter === 'flagged') {
      return b.status === 'borderline' || b.status === 'elevated' || b.status === 'low'
    }
    return true
  })

  const selectedBiomarker: LabBiomarker | undefined =
    activeBiomarkers.find((b) => b.id === selectedBiomarkerId) || activeBiomarkers[0] || BIOMARKERS[0]

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text)
    setCopiedId(id)
    setTimeout(() => setCopiedId(null), 2500)
  }

  const getStatusBadge = (status: LabBiomarker['status']) => {
    switch (status) {
      case 'optimal':
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-bold text-emerald-600 dark:text-emerald-400">
            <Check className="h-3 w-3" /> Optimal
          </span>
        )
      case 'normal':
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-bold text-sky-600 dark:text-sky-400">
            <ShieldCheck className="h-3 w-3" /> Normal
          </span>
        )
      case 'borderline':
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-bold text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-3 w-3" /> Borderline
          </span>
        )
      case 'elevated':
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-[11px] font-bold text-rose-600 dark:text-rose-400">
            <TrendingUp className="h-3 w-3" /> Elevated
          </span>
        )
      case 'low':
        return (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-bold text-amber-600 dark:text-amber-400">
            <Info className="h-3 w-3" /> Low
          </span>
        )
    }
  }

  // Empty State when zero reports / biomarkers have been extracted for this user
  if (BIOMARKERS.length === 0) {
    return (
      <div
        className={`rounded-3xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#070d18] text-slate-900 dark:text-white shadow-xl p-10 text-center ${className}`}
      >
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-sky-500/10 text-sky-500">
          <FlaskConical className="h-6 w-6" />
        </div>
        <h3 className="text-base font-bold text-slate-900 dark:text-white">
          No Lab Biomarkers Extracted Yet
        </h3>
        <p className="mx-auto mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">
          Upload and process a medical report containing quantitative lab values, cardiac biomarkers, or vital signs to inspect your real-time anatomical telemetry.
        </p>
      </div>
    )
  }

  return (
    <div
      className={`rounded-3xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#070d18] text-slate-900 dark:text-white shadow-xl overflow-hidden backdrop-blur-xl transition-all ${className}`}
    >
      {/* --- TOP CONTROL BAR & MODE SELECTOR --- */}
      <div className="flex flex-col gap-4 border-b border-slate-200 dark:border-white/10 bg-slate-50/80 dark:bg-[#0d1627]/60 p-5 md:flex-row md:items-center md:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-tr from-sky-500 to-indigo-600 text-white shadow-md shadow-sky-500/20">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white tracking-tight">
                Interactive Clinical & Lab Mechanism Explainer
              </h3>
              <span className="hidden sm:inline-flex rounded-full bg-emerald-500/10 dark:bg-emerald-500/20 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-300 border border-emerald-500/30">
                Live Report Synced ({BIOMARKERS.length})
              </span>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
              {reportTitle ? `${reportTitle} • ` : 'Your Medical Record • '}
              Anatomical & Cellular Telemetry Visualizer
            </p>
          </div>
        </div>

        {/* Mode Tabs */}
        <div className="flex flex-wrap items-center gap-1.5 rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#091120] p-1.5 shadow-xs">
          <button
            onClick={() => setActiveMode('hematology')}
            className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
              activeMode === 'hematology'
                ? 'bg-rose-500 text-white shadow-md shadow-rose-500/25'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <Droplets className="h-3.5 w-3.5" />
            <span>Hematology ({countsByMode.hematology})</span>
          </button>

          <button
            onClick={() => setActiveMode('cardiovascular')}
            className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
              activeMode === 'cardiovascular'
                ? 'bg-sky-600 text-white shadow-md shadow-sky-600/25'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <Heart className="h-3.5 w-3.5" />
            <span>Cardiovascular ({countsByMode.cardiovascular})</span>
          </button>

          <button
            onClick={() => setActiveMode('metabolic')}
            className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
              activeMode === 'metabolic'
                ? 'bg-emerald-600 text-white shadow-md shadow-emerald-600/25'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <Zap className="h-3.5 w-3.5" />
            <span>Metabolic & Vitals ({countsByMode.metabolic})</span>
          </button>
        </div>
      </div>

      {/* --- SECONDARY CONTROLS --- */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-3 border-b border-slate-100 dark:border-white/5 bg-slate-50/40 dark:bg-white/[0.01] text-xs">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-slate-500 dark:text-slate-400">View Controls:</span>
          <button
            onClick={() => setShowLeaderLines(!showLeaderLines)}
            className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-semibold transition-colors ${
              showLeaderLines
                ? 'border-sky-500/40 bg-sky-500/10 text-sky-600 dark:text-sky-300'
                : 'border-slate-200 dark:border-white/10 text-slate-500 hover:text-slate-800 dark:text-slate-400'
            }`}
          >
            <Compass className="h-3 w-3" />
            {showLeaderLines ? 'Hide HUD Leader Lines' : 'Show HUD Leader Lines'}
          </button>

          <button
            onClick={() => setStatusFilter(statusFilter === 'all' ? 'flagged' : 'all')}
            className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-semibold transition-colors ${
              statusFilter === 'flagged'
                ? 'border-rose-500/40 bg-rose-500/10 text-rose-600 dark:text-rose-300'
                : 'border-slate-200 dark:border-white/10 text-slate-500 hover:text-slate-800 dark:text-slate-400'
            }`}
          >
            <SlidersHorizontal className="h-3 w-3" />
            {statusFilter === 'flagged' ? 'Showing Flagged Only' : 'Filter Flagged'}
          </button>
        </div>

        <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
          <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
          <span>Real extracted report values • Click any card to inspect mechanism</span>
        </div>
      </div>

      {/* --- VISUAL CANVAS & INTERACTIVE HUD STAGE --- */}
      <div className="relative min-h-[460px] w-full overflow-hidden bg-gradient-to-b from-slate-100/70 via-slate-50 to-white dark:from-[#091120] dark:via-[#070d18] dark:to-[#050810] p-4 lg:p-8">
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#e2e8f018_1px,transparent_1px),linear-gradient(to_bottom,#e2e8f018_1px,transparent_1px)] dark:bg-[linear-gradient(to_right,#1e293b22_1px,transparent_1px),linear-gradient(to_bottom,#1e293b22_1px,transparent_1px)] bg-[size:32px_32px] pointer-events-none" />

        {activeBiomarkers.length === 0 ? (
          <div className="relative z-10 flex h-[400px] flex-col items-center justify-center text-center px-6">
            <Info className="h-8 w-8 text-slate-400 mb-3" />
            <h4 className="text-sm font-bold text-slate-800 dark:text-white">
              No {activeMode} values measured in uploaded reports
            </h4>
            <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">
              {statusFilter === 'flagged'
                ? 'No flagged abnormalities matched in this panel.'
                : 'Your uploaded reports did not report quantitative analytes for this category.'}
            </p>
            {statusFilter === 'flagged' && (
              <button
                onClick={() => setStatusFilter('all')}
                className="mt-3 rounded-lg bg-sky-500/15 px-3 py-1.5 text-xs font-semibold text-sky-400 hover:bg-sky-500/25"
              >
                Show All Metrics
              </button>
            )}
          </div>
        ) : (
          <div className={`relative mx-auto flex ${compact ? 'h-[440px]' : 'h-[520px]'} w-full max-w-4xl items-center justify-center`}>
            {/* SVG Anatomical Background per Mode */}
            <svg
              className="absolute inset-0 h-full w-full select-none"
              viewBox="0 0 1000 700"
              preserveAspectRatio="xMidYMid meet"
            >
              <defs>
                <radialGradient id="rbcShade" cx="40%" cy="40%" r="60%">
                  <stop offset="0%" stopColor="#ff4d6d" />
                  <stop offset="50%" stopColor="#e60039" />
                  <stop offset="85%" stopColor="#a30029" />
                  <stop offset="100%" stopColor="#590016" />
                </radialGradient>
                <radialGradient id="wbcCapsule" cx="35%" cy="35%" r="65%">
                  <stop offset="0%" stopColor="#e0e7ff" stopOpacity="0.9" />
                  <stop offset="60%" stopColor="#4f46e5" stopOpacity="0.3" />
                  <stop offset="100%" stopColor="#312e81" stopOpacity="0.8" />
                </radialGradient>
                <linearGradient id="aortaGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#ef4444" />
                  <stop offset="100%" stopColor="#991b1b" />
                </linearGradient>
                <linearGradient id="venaCavaGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stopColor="#38bdf8" />
                  <stop offset="100%" stopColor="#0369a1" />
                </linearGradient>
                <radialGradient id="heartMyo" cx="45%" cy="40%" r="65%">
                  <stop offset="0%" stopColor="#f87171" />
                  <stop offset="45%" stopColor="#dc2626" />
                  <stop offset="100%" stopColor="#450a0a" />
                </radialGradient>
                <linearGradient id="kidneyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#b91c1c" />
                  <stop offset="100%" stopColor="#450a0a" />
                </linearGradient>
                <filter id="glowBloom" x="-20%" y="-20%" width="140%" height="140%">
                  <feGaussianBlur stdDeviation="8" result="blur" />
                  <feComposite in="SourceGraphic" in2="blur" operator="over" />
                </filter>
              </defs>

              {activeMode === 'hematology' && (
                <g transform="translate(500, 340)">
                  <g transform="translate(-50, -80) rotate(12)">
                    <ellipse cx="0" cy="0" rx="80" ry="58" fill="url(#rbcShade)" filter="url(#glowBloom)" />
                    <ellipse cx="0" cy="0" rx="40" ry="26" fill="#7a001e" opacity="0.6" />
                  </g>
                  <g transform="translate(55, -100) rotate(-18)">
                    <ellipse cx="0" cy="0" rx="76" ry="54" fill="url(#rbcShade)" />
                    <ellipse cx="0" cy="0" rx="38" ry="25" fill="#7a001e" opacity="0.6" />
                  </g>
                  <circle cx="0" cy="120" r="105" fill="url(#wbcCapsule)" stroke="#a5b4fc" strokeWidth="2" opacity="0.85" />
                  <circle cx="-25" cy="100" r="30" fill="#4338ca" />
                  <circle cx="25" cy="130" r="28" fill="#312e81" />
                </g>
              )}

              {activeMode === 'cardiovascular' && (
                <g>
                  <g opacity="0.16" stroke="#94a3b8" strokeWidth="2.5" fill="none">
                    <path d="M 400 90 Q 500 110 600 90" />
                    <path d="M 500 110 L 500 380" strokeWidth="4" />
                    <path d="M 500 180 Q 310 200 230 290" />
                    <path d="M 500 180 Q 690 200 770 290" />
                    <path d="M 500 260 Q 320 300 240 420" />
                    <path d="M 500 260 Q 680 300 760 420" />
                  </g>
                  <g transform="translate(500, 310)">
                    <path d="M 12 110 L 12 270" stroke="url(#aortaGrad)" strokeWidth="18" strokeLinecap="round" />
                    <path d="M -16 110 L -16 270" stroke="url(#venaCavaGrad)" strokeWidth="16" strokeLinecap="round" />
                    <path d="M -45 -140 L -45 -20" stroke="url(#venaCavaGrad)" strokeWidth="20" strokeLinecap="round" />
                    <path d="M -15 -20 C -15 -140, 50 -140, 50 -20" fill="none" stroke="url(#aortaGrad)" strokeWidth="24" strokeLinecap="round" />
                    <path d="M -20 -15 C 20 -40, 60 -15, 110 -20" fill="none" stroke="#38bdf8" strokeWidth="16" strokeLinecap="round" />
                    <path d="M -20 -15 C -40 -35, -80 -15, -110 -20" fill="none" stroke="#38bdf8" strokeWidth="15" strokeLinecap="round" />
                    <path
                      d="M 0 -20 C 50 -60, 110 0, 85 80 C 65 140, 15 170, 0 180 C -15 170, -75 140, -85 70 C -95 10, -50 -60, 0 -20 Z"
                      fill="url(#heartMyo)"
                      filter="url(#glowBloom)"
                    />
                    <path d="M 5 0 Q -15 50, -25 120 M -10 65 Q 10 90, 15 130" fill="none" stroke="#fee2e2" strokeWidth="3.5" strokeLinecap="round" opacity="0.75" />
                  </g>
                </g>
              )}

              {activeMode === 'metabolic' && (
                <g transform="translate(500, 390)">
                  <path d="M -110 -40 C -70 -70, -40 -30, -50 20 C -60 70, -100 60, -120 20 C -135 -10, -130 -30, -110 -40 Z" fill="url(#kidneyGrad)" filter="url(#glowBloom)" />
                  <path d="M 110 -40 C 70 -70, 40 -30, 50 20 C 60 70, 100 60, 120 20 C 135 -10, 130 -30, 110 -40 Z" fill="url(#kidneyGrad)" filter="url(#glowBloom)" />
                  <path d="M -50 0 L 0 0 L 50 0" stroke="#ef4444" strokeWidth="8" strokeLinecap="round" />
                </g>
              )}

              {/* Leader Lines */}
              {showLeaderLines &&
                activeBiomarkers.map((b) => {
                  const isSelected = selectedBiomarker?.id === b.id
                  const tx = b.leaderLine.targetX * 10
                  const ty = b.leaderLine.targetY * 7
                  const cx = b.leaderLine.cardX * 10
                  const cy = b.leaderLine.cardY * 7
                  const midX = b.leaderLine.bendDirection === 'left' ? cx + 60 : cx - 60

                  return (
                    <g key={b.id} className="transition-all duration-300">
                      <path
                        d={`M ${tx} ${ty} L ${midX} ${cy} L ${cx} ${cy}`}
                        fill="none"
                        stroke={isSelected ? '#38bdf8' : '#94a3b8'}
                        strokeWidth={isSelected ? '2.5' : '1.5'}
                        strokeDasharray={isSelected ? 'none' : '4 4'}
                        strokeOpacity={isSelected ? '1' : '0.45'}
                      />
                      <circle
                        cx={tx}
                        cy={ty}
                        r={isSelected ? '7' : '4.5'}
                        fill={isSelected ? '#38bdf8' : '#e2e8f0'}
                        stroke={isSelected ? '#0284c7' : '#64748b'}
                        strokeWidth="2"
                        className="cursor-pointer"
                        onClick={() => setSelectedBiomarkerId(b.id)}
                      />
                    </g>
                  )
                })}
            </svg>

            {/* Floating Biomarker HUD Cards */}
            {activeBiomarkers.map((b) => {
              const isSelected = selectedBiomarker?.id === b.id
              const isLeft = b.leaderLine.bendDirection === 'left'

              return (
                <motion.div
                  key={b.id}
                  initial={{ opacity: 0, scale: 0.95 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ duration: 0.2 }}
                  style={{
                    position: 'absolute',
                    top: `${b.leaderLine.cardY}%`,
                    left: isLeft ? `${b.leaderLine.cardX}%` : undefined,
                    right: !isLeft ? `${100 - b.leaderLine.cardX}%` : undefined,
                    transform: 'translate(-50%, -50%)',
                  }}
                  className="z-10 w-56 sm:w-64"
                >
                  <div
                    onClick={() => setSelectedBiomarkerId(b.id)}
                    className={`group cursor-pointer rounded-2xl border p-3 backdrop-blur-xl transition-all duration-300 shadow-md ${
                      isSelected
                        ? 'border-sky-500 bg-white/95 dark:bg-[#0c1626]/95 ring-2 ring-sky-500/30 shadow-sky-500/15'
                        : 'border-slate-200/90 dark:border-white/10 bg-white/80 dark:bg-[#091120]/80 hover:border-slate-300 dark:hover:border-white/20'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                        {b.name}
                      </span>
                      {getStatusBadge(b.status)}
                    </div>

                    <div className="mt-1 flex items-baseline gap-1.5">
                      <span className="text-xl font-black text-slate-900 dark:text-white tracking-tight">
                        {b.value}
                      </span>
                      <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">{b.unit}</span>
                    </div>

                    <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500 dark:text-slate-400">
                      <span>Ref: {b.referenceRange}</span>
                      <span className="font-semibold text-sky-600 dark:text-sky-400 group-hover:underline">
                        Details &rarr;
                      </span>
                    </div>
                  </div>
                </motion.div>
              )
            })}
          </div>
        )}
      </div>

      {/* --- BOTTOM DEEP-DIVE CLINICAL MECHANISM PANEL --- */}
      {selectedBiomarker && (
        <AnimatePresence mode="wait">
          <motion.div
            key={selectedBiomarker.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.2 }}
            className="border-t border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0b1322]/80 p-6 backdrop-blur-md"
          >
            <div className="grid gap-6 md:grid-cols-3">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {selectedBiomarker.organSystem}
                  </span>
                  {getStatusBadge(selectedBiomarker.status)}
                </div>

                <div>
                  <h4 className="text-xl font-black text-slate-900 dark:text-white tracking-tight">
                    {selectedBiomarker.name}
                  </h4>
                  <p className="text-xs text-sky-600 dark:text-sky-400 font-semibold mt-0.5">
                    Anatomical Site: {selectedBiomarker.anatomicalSite}
                  </p>
                </div>

                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#080e1a] p-3.5 shadow-xs">
                  <div className="flex items-baseline justify-between">
                    <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Measured Value:</span>
                    <span className="text-2xl font-black text-slate-900 dark:text-white">
                      {selectedBiomarker.value}{' '}
                      <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                        {selectedBiomarker.unit}
                      </span>
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between border-t border-slate-100 dark:border-white/5 pt-2 text-xs text-slate-600 dark:text-slate-400">
                    <span>Reference Range:</span>
                    <span className="font-bold text-slate-900 dark:text-slate-200">
                      {selectedBiomarker.referenceRange}
                    </span>
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  <Info className="h-3.5 w-3.5 text-sky-500" />
                  <span>How This Works In Your Body</span>
                </div>
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#080e1a] p-4 text-xs leading-relaxed text-slate-700 dark:text-slate-300 shadow-xs">
                  {selectedBiomarker.patientExplanation}
                </div>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 italic">
                  *Values synchronized directly from your uploaded medical reports.
                </p>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                    <span>Clinical Significance & Action</span>
                  </div>
                  <button
                    onClick={() =>
                      handleCopy(
                        selectedBiomarker.id,
                        `${selectedBiomarker.name} (${selectedBiomarker.value} ${selectedBiomarker.unit}): ${selectedBiomarker.patientExplanation} Recommendation: ${selectedBiomarker.actionAdvice}`
                      )
                    }
                    className="flex items-center gap-1 rounded-lg border border-slate-200 dark:border-white/10 bg-white dark:bg-white/5 px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white transition-colors"
                  >
                    {copiedId === selectedBiomarker.id ? (
                      <>
                        <Check className="h-3 w-3 text-emerald-500" />
                        <span className="text-emerald-500 font-bold">Copied!</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3" />
                        <span>Copy</span>
                      </>
                    )}
                  </button>
                </div>

                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#080e1a] p-4 space-y-2.5 shadow-xs">
                  <div className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
                    <span className="font-bold text-slate-900 dark:text-white">Interpretation: </span>
                    {selectedBiomarker.clinicalSignificance}
                  </div>
                  <div className="border-t border-slate-100 dark:border-white/5 pt-2 text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
                    <span className="font-bold text-emerald-600 dark:text-emerald-400">Clinical Guidance: </span>
                    {selectedBiomarker.actionAdvice}
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      )}
    </div>
  )
}

export default InteractiveLabVisualizer
