import React from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  User, Shield, FileText, Bell, Bot, Activity,
  Pill, AlertTriangle, FlaskConical, Upload,
  Calendar, ChevronRight, RefreshCw, Sparkles,
  Heart, Stethoscope, Apple, Dumbbell,
  CheckCircle2, Clock, Download, Eye,
} from 'lucide-react'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis,
  CartesianGrid, Tooltip, ReferenceLine,
} from 'recharts'
import { useAuth } from '@/hooks/useAuth'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { SectionCard } from '@/components/dashboard/SectionCard'
import { RiskBadge } from '@/components/dashboard/RiskBadge'
import { EmptyState } from '@/components/dashboard/EmptyState'
import { CardSkeleton, StatSkeleton } from '@/components/dashboard/Skeleton'
import { fetchDashboard } from '@/services/dashboardService'
import { emptyFullDashboard, fetchFullDashboard, fetchKnowledgeGraph } from '@/services/healthService'
import { KnowledgeGraphExplorer } from '@/components/dashboard/KnowledgeGraphExplorer'
import { getInitials, formatDate, formatFileSize } from '@/lib/utils'
import type { DashboardResponse } from '@/types/dashboard'
import type {
  FullDashboardData, RiskLevel, MedicationStatus,
  InteractionSeverity, KnowledgeGraphData,
} from '@/types/health'

// ─── Dual-Theme Semantic Helpers ──────────────────────────────────────────────

const riskColor: Record<RiskLevel, string> = {
  low: 'text-emerald-700 dark:text-green-400',
  moderate: 'text-amber-800 dark:text-yellow-400',
  high: 'text-rose-700 dark:text-red-400',
  critical: 'text-red-800 dark:text-red-300 font-bold',
}

const medStatusCfg: Record<MedicationStatus, { label: string; cls: string }> = {
  active: { label: 'Active', cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-green-300' },
  paused: { label: 'Paused', cls: 'border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-yellow-300' },
  completed: { label: 'Completed', cls: 'border-blue-500/30 bg-blue-500/10 text-blue-800 dark:text-blue-300' },
  discontinued: { label: 'Stopped', cls: 'border-rose-500/30 bg-rose-500/10 text-rose-800 dark:text-red-300' },
}

const interactionColor: Record<InteractionSeverity, string> = {
  low: 'border-l-emerald-500 bg-emerald-50/70 dark:bg-emerald-500/10',
  moderate: 'border-l-amber-500 bg-amber-50/70 dark:bg-amber-500/10',
  high: 'border-l-rose-500 bg-rose-50/70 dark:bg-rose-500/10',
}

const labStatusColor = {
  normal: 'text-emerald-600 dark:text-green-400',
  low: 'text-sky-600 dark:text-blue-400',
  high: 'text-amber-600 dark:text-orange-400',
  critical: 'text-rose-600 dark:text-red-400',
}

const reportStatusCfg: Record<string, { label: string; cls: string }> = {
  uploaded: { label: 'Uploaded', cls: 'border-blue-500/30 bg-blue-500/10 text-blue-700 dark:text-blue-300' },
  pending: { label: 'Pending', cls: 'border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-yellow-300' },
  processing: { label: 'Processing', cls: 'border-purple-500/30 bg-purple-500/10 text-purple-700 dark:text-purple-300' },
  processed: { label: 'Done', cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-green-300' },
  completed: { label: 'Done', cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-green-300' },
  failed: { label: 'Failed', cls: 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-red-300' },
}

const getReportStatusCfg = (s: string) =>
  reportStatusCfg[s] ?? { label: s, cls: 'border-slate-200 dark:border-white/20 bg-slate-100 dark:bg-white/5 text-slate-700 dark:text-white/60' }

const hour = new Date().getHours()
const greeting = hour < 12 ? 'Good Morning' : hour < 18 ? 'Good Afternoon' : 'Good Evening'

// ─── 1. Welcome Card ──────────────────────────────────────────────────────────

const WelcomeCard = ({ data }: { data: DashboardResponse }) => {
  const { user } = useAuth()
  const name = data.user?.profile?.full_name ?? data.user?.display_name ?? user?.displayName ?? 'Patient'
  const initials = getInitials(name)
  const photoURL = data.user?.photo_url ?? user?.photoURL

  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      className="relative overflow-hidden rounded-2xl border border-sky-200/80 dark:border-meditra-500/25 bg-gradient-to-br from-sky-50/90 via-white to-blue-50/50 dark:from-meditra-500/15 dark:via-cyan-500/5 dark:to-transparent p-6 shadow-xs transition-colors"
    >
      <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-meditra-500/10 blur-3xl pointer-events-none" />
      <div className="absolute -left-6 bottom-0 h-32 w-32 rounded-full bg-cyan-400/5 blur-2xl pointer-events-none" />
      <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <div className="relative flex-shrink-0">
            {photoURL ? (
              <img src={photoURL} alt={name} className="h-16 w-16 rounded-2xl object-cover ring-2 ring-meditra-500/40" />
            ) : (
              <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-meditra-500 to-cyan-400 text-xl font-bold text-white shadow-md shadow-meditra-500/30">
                {initials}
              </div>
            )}
            <span className="absolute -bottom-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500 ring-2 ring-white dark:ring-[#0B1220]" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-meditra-600 dark:text-meditra-400" />
              <span className="text-xs font-semibold uppercase tracking-widest text-meditra-600 dark:text-meditra-400">{greeting}</span>
            </div>
            <h1 className="mt-0.5 text-2xl font-bold text-slate-900 dark:text-white tracking-tight">{name}</h1>
            <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-600 dark:text-slate-400">
              <span className="flex items-center gap-1">
                <User className="h-3 w-3" /> ID: {data.user?.uid?.slice(0, 12)}...
              </span>
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                Last login: {data.user?.last_login_at ? formatDate(data.user.last_login_at) : 'Active now'}
              </span>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 sm:flex-col sm:items-end">
          {data.user?.profile?.blood_group && (
            <span className="rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-1 text-xs font-semibold text-red-700 dark:text-red-300">
              🩸 {data.user.profile.blood_group}
            </span>
          )}
          {data.user?.profile?.age && (
            <span className="rounded-xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-white/5 px-3 py-1 text-xs font-medium text-slate-600 dark:text-slate-400">
              Age {data.user.profile.age} • {data.user.profile.gender ?? 'N/A'}
            </span>
          )}
        </div>
      </div>
    </motion.div>
  )
}

// ─── 2. Health Summary Stats (4 KPI Cards) ────────────────────────────────────

const HealthSummaryStats = ({
  data,
  health,
}: {
  data: DashboardResponse
  health: FullDashboardData
}) => {
  const risk = health.clinical_recommendations?.overall_risk ?? null
  const stats = data.stats
  const lastReport = data.recent_reports?.[0]

  const cards = [
    {
      label: 'Overall Risk',
      value: risk ? risk.charAt(0).toUpperCase() + risk.slice(1) : 'Not Assessed',
      sub: risk ? 'AI Assessed' : (stats?.total_reports === 0 ? 'Upload a report' : 'Pending Assessment'),
      icon: <Shield className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />,
      iconBg: 'bg-emerald-50 dark:bg-emerald-500/20',
      valueColor: risk ? riskColor[risk] : 'text-slate-600 dark:text-slate-300',
      delay: 0.05,
    },
    {
      label: 'Total Reports',
      value: stats?.total_reports ?? 0,
      sub: `${stats?.reports_this_month ?? 0} this month`,
      icon: <FileText className="h-5 w-5 text-blue-600 dark:text-blue-400" />,
      iconBg: 'bg-blue-50 dark:bg-meditra-500/20',
      valueColor: 'text-slate-900 dark:text-white',
      delay: 0.1,
    },
    {
      label: 'Latest Status',
      value: lastReport ? getReportStatusCfg(lastReport.status).label : 'Ready',
      sub: lastReport ? formatDate(lastReport.created_at) : 'No reports in queue',
      icon: <Activity className="h-5 w-5 text-cyan-600 dark:text-cyan-400" />,
      iconBg: 'bg-cyan-50 dark:bg-cyan-500/20',
      valueColor: 'text-slate-900 dark:text-white',
      delay: 0.15,
    },
    {
      label: 'Processing',
      value: stats?.processing_reports ?? 0,
      sub: 'In pipeline',
      icon: <Clock className="h-5 w-5 text-purple-600 dark:text-purple-400" />,
      iconBg: 'bg-purple-50 dark:bg-purple-500/20',
      valueColor: 'text-slate-900 dark:text-white',
      delay: 0.2,
    },
  ]

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {cards.map((c) => (
        <motion.div
          key={c.label}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: c.delay }}
          className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-5 shadow-sm hover:shadow-md transition-all"
        >
          <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${c.iconBg}`}>
            {c.icon}
          </div>
          <div className={`mt-4 text-2xl font-bold tracking-tight ${c.valueColor}`}>{c.value}</div>
          <div className="mt-0.5 text-sm font-medium text-slate-600 dark:text-slate-400">{c.label}</div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-500">{c.sub}</div>
        </motion.div>
      ))}
    </div>
  )
}

// ─── 3. Medical Conditions ────────────────────────────────────────────────────

const ConditionsSection = ({ health }: { health: FullDashboardData }) => (
  <SectionCard
    title="Medical Conditions"
    icon={<Stethoscope className="h-4 w-4" />}
    delay={0.1}
  >
    {health.conditions.length === 0 ? (
      <EmptyState
        icon={<Stethoscope className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
        title="No conditions detected"
        description="Upload and process a report to detect medical conditions."
      />
    ) : (
      <div className="flex flex-wrap gap-3">
        {health.conditions.map((c) => (
          <div
            key={c.name}
            className="flex items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-800/40 px-3 py-2"
          >
            <RiskBadge level={c.severity} />
            <span className="text-sm font-medium text-slate-900 dark:text-white">{c.name}</span>
            {c.icd_code && (
              <span className="text-xs text-slate-500 dark:text-slate-400">{c.icd_code}</span>
            )}
          </div>
        ))}
      </div>
    )}
  </SectionCard>
)

// ─── 4. Medications ───────────────────────────────────────────────────────────

const MedicationsSection = ({ health }: { health: FullDashboardData }) => (
  <SectionCard
    title="Current Medications"
    icon={<Pill className="h-4 w-4" />}
    delay={0.15}
  >
    {health.medications.length === 0 ? (
      <EmptyState
        icon={<Pill className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
        title="No medications on record"
        description="Medications extracted from your reports will appear here."
      />
    ) : (
      <div className="space-y-3">
        {health.medications.map((med, i) => {
          const cfg = medStatusCfg[med.status] ?? medStatusCfg.active
          return (
            <div
              key={i}
              className="flex flex-col gap-2 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/30 p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg bg-meditra-500/10 text-meditra-600 dark:text-meditra-400">
                  <Pill className="h-4 w-4" />
                </div>
                <div>
                  <p className="font-semibold text-slate-900 dark:text-white text-sm">{med.name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                    {med.dosage} · {med.frequency}
                  </p>
                </div>
              </div>
              <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold self-start sm:self-auto ${cfg.cls}`}>
                {cfg.label}
              </span>
            </div>
          )
        })}
      </div>
    )}
  </SectionCard>
)

// ─── 5. Medication Safety ─────────────────────────────────────────────────────

const InteractionRow = ({
  severity,
  left,
  right,
  description,
}: {
  severity: InteractionSeverity
  left: string
  right: string
  description: string
}) => (
  <div className={`rounded-xl border-l-4 p-4 border border-slate-200/70 dark:border-slate-800 ${interactionColor[severity]}`}>
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-sm font-semibold text-slate-900 dark:text-white">{left}</span>
      <span className="text-slate-400 dark:text-slate-500">↔</span>
      <span className="text-sm font-semibold text-slate-900 dark:text-white">{right}</span>
      <RiskBadge level={severity} className="ml-auto" />
    </div>
    <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{description}</p>
  </div>
)

const MedicationSafetySection = ({ health }: { health: FullDashboardData }) => {
  const { drug_drug, drug_disease, drug_food } = health.medication_safety
  const total = drug_drug.length + drug_disease.length + drug_food.length

  return (
    <SectionCard
      title="Medication Safety"
      subtitle={total > 0 ? `${total} interaction${total > 1 ? 's' : ''} detected` : undefined}
      icon={<AlertTriangle className="h-4 w-4" />}
      delay={0.2}
    >
      {total === 0 ? (
        <EmptyState
          icon={<Shield className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
          title="No interactions detected"
          description="Medication safety analysis will appear after report processing."
        />
      ) : (
        <div className="space-y-5">
          {drug_drug.length > 0 && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-400">Drug–Drug</p>
              <div className="space-y-2">
                {drug_drug.map((d, i) => (
                  <InteractionRow key={i} severity={d.severity} left={d.drug_a} right={d.drug_b} description={d.description} />
                ))}
              </div>
            </div>
          )}
          {drug_disease.length > 0 && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-400">Drug–Disease</p>
              <div className="space-y-2">
                {drug_disease.map((d, i) => (
                  <InteractionRow key={i} severity={d.severity} left={d.drug} right={d.condition} description={d.description} />
                ))}
              </div>
            </div>
          )}
          {drug_food.length > 0 && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-400">Drug–Food</p>
              <div className="space-y-2">
                {drug_food.map((d, i) => (
                  <InteractionRow key={i} severity={d.severity} left={d.drug} right={d.food} description={d.description} />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </SectionCard>
  )
}

// ─── 6. AI Clinical Recommendations ──────────────────────────────────────────

const RecommendationGroup = ({
  icon,
  label,
  items,
  accent = 'text-meditra-600 dark:text-meditra-400',
}: {
  icon: React.ReactNode
  label: string
  items: string[]
  accent?: string
}) => {
  if (items.length === 0) return null
  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <span className={accent}>{icon}</span>
        <p className="text-xs font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-400">{label}</p>
      </div>
      <ul className="space-y-1.5">
        {items.map((item, i) => (
          <li key={i} className="flex items-start gap-2 text-sm text-slate-700 dark:text-slate-300">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 flex-shrink-0 text-meditra-500 dark:text-meditra-400" />
            {item}
          </li>
        ))}
      </ul>
    </div>
  )
}

const ClinicalRecommendationsSection = ({ health }: { health: FullDashboardData }) => {
  const rec = health.clinical_recommendations
  return (
    <SectionCard
      title="AI Clinical Recommendations"
      icon={<Bot className="h-4 w-4" />}
      delay={0.25}
      action={rec ? <RiskBadge level={rec.overall_risk} /> : undefined}
    >
      {!rec ? (
        <EmptyState
          icon={<Bot className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
          title="No AI analysis yet"
          description="Upload and process a report to receive personalised AI recommendations."
          action
        />
      ) : (
        <div className="space-y-5">
          {rec.risk_explanation && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-800/40 p-4">
              <p className="text-sm text-slate-700 dark:text-slate-300">{rec.risk_explanation}</p>
            </div>
          )}
          <div className="grid gap-5 sm:grid-cols-2">
            <RecommendationGroup icon={<Shield className="h-3.5 w-3.5" />} label="Precautions" items={rec.precautions} />
            <RecommendationGroup icon={<Heart className="h-3.5 w-3.5" />} label="Self-care" items={rec.self_care} accent="text-pink-600 dark:text-pink-400" />
            <RecommendationGroup icon={<Apple className="h-3.5 w-3.5" />} label="Diet" items={rec.diet} accent="text-emerald-600 dark:text-green-400" />
            <RecommendationGroup icon={<Dumbbell className="h-3.5 w-3.5" />} label="Lifestyle" items={rec.lifestyle} accent="text-amber-600 dark:text-yellow-400" />
            <RecommendationGroup icon={<AlertTriangle className="h-3.5 w-3.5" />} label="Medication Alerts" items={rec.medication_alerts} accent="text-orange-600 dark:text-orange-400" />
            <RecommendationGroup icon={<Stethoscope className="h-3.5 w-3.5" />} label="Consult Doctor" items={rec.consult_doctor} accent="text-cyan-600 dark:text-cyan-400" />
          </div>
        </div>
      )}
    </SectionCard>
  )
}

// ─── 7. Lab Results ───────────────────────────────────────────────────────────

const LabChart = ({
  name,
  unit,
  trend,
  latestValue,
  normalMin,
  normalMax,
  status,
}: {
  name: string
  unit: string
  trend: { date: string; value: number }[]
  latestValue: number
  normalMin: number
  normalMax: number
  status: string
}) => {
  const color = labStatusColor[status as keyof typeof labStatusColor] ?? 'text-slate-900 dark:text-white'
  const lineColor =
    status === 'normal' ? '#0ea5e9' :
    status === 'high' ? '#f97316' :
    status === 'critical' ? '#ef4444' : '#60a5fa'

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 p-4">
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="text-sm font-semibold text-slate-900 dark:text-white">{name}</p>
          <p className={`text-lg font-bold mt-0.5 ${color}`}>
            {latestValue} <span className="text-xs font-normal text-slate-500 dark:text-slate-400">{unit}</span>
          </p>
        </div>
        <div className="text-right">
          <p className="text-xs text-slate-500 dark:text-slate-400">Normal range</p>
          <p className="text-xs font-medium text-slate-700 dark:text-slate-300">{normalMin}–{normalMax} {unit}</p>
        </div>
      </div>
      {trend.length > 1 ? (
        <ResponsiveContainer width="100%" height={80}>
          <LineChart data={trend} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
            <XAxis dataKey="date" tick={{ fontSize: 9, fill: '#64748b' }} tickFormatter={(v) => v.slice(5)} />
            <YAxis tick={{ fontSize: 9, fill: '#64748b' }} />
            <Tooltip
              contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 10, fontSize: 11, color: '#f8fafc' }}
              labelStyle={{ color: '#94a3b8' }}
              itemStyle={{ color: lineColor }}
            />
            <ReferenceLine y={normalMin} stroke="#94a3b8" strokeDasharray="3 3" />
            <ReferenceLine y={normalMax} stroke="#94a3b8" strokeDasharray="3 3" />
            <Line type="monotone" dataKey="value" stroke={lineColor} strokeWidth={2} dot={{ fill: lineColor, r: 3 }} activeDot={{ r: 5 }} />
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <p className="text-xs text-slate-500 dark:text-slate-400 text-center py-4">Not enough data for trend</p>
      )}
    </div>
  )
}

const LabResultsSection = ({ health }: { health: FullDashboardData }) => (
  <SectionCard
    title="Laboratory Results"
    icon={<FlaskConical className="h-4 w-4" />}
    delay={0.3}
  >
    {health.lab_results.length === 0 ? (
      <EmptyState
        icon={<FlaskConical className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
        title="No lab results"
        description="Processed reports with lab values will display charts here."
        action
      />
    ) : (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {health.lab_results.map((lab) => (
          <LabChart key={lab.name} name={lab.name} unit={lab.unit}
            trend={lab.trend} latestValue={lab.latest_value}
            normalMin={lab.normal_min} normalMax={lab.normal_max} status={lab.status} />
        ))}
      </div>
    )}
  </SectionCard>
)

// ─── 8. Recent Reports ────────────────────────────────────────────────────────

const RecentReportsSection = ({ data, navigate }: { data: DashboardResponse; navigate: (to: string) => void }) => (
  <SectionCard
    title="Recent Medical Reports"
    icon={<FileText className="h-4 w-4" />}
    delay={0.1}
    action={
      <button onClick={() => navigate('/dashboard/history')}
        className="flex items-center gap-1 text-xs font-semibold text-meditra-600 dark:text-meditra-400 hover:text-meditra-700 dark:hover:text-meditra-300 transition-colors">
        View all <ChevronRight className="h-3 w-3" />
      </button>
    }
  >
    {data.recent_reports.length === 0 ? (
      <EmptyState title="No reports uploaded" description="Upload your first medical report to get started." action />
    ) : (
      <div className="space-y-3">
        {data.recent_reports.map((r) => {
          const cfg = getReportStatusCfg(r.status)
          const isEmptyFile = r.file_size === 0
          return (
            <div key={r.file_id}
              className="flex flex-col gap-2 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/30 p-4 sm:flex-row sm:items-center sm:gap-4 transition-colors">
              <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-meditra-500/10 text-meditra-600 dark:text-meditra-400">
                <FileText className="h-5 w-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="break-words text-sm font-semibold text-slate-900 dark:text-white">{r.original_filename}</p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400 mt-1">
                  <span>{r.mime_type.split('/')[1]?.toUpperCase()}</span>
                  <span>·</span>
                  <span className={isEmptyFile ? 'text-amber-700 dark:text-amber-400 font-semibold' : ''}>
                    {formatFileSize(r.file_size)}
                  </span>
                  <span>·</span>
                  <span>{formatDate(r.created_at)}</span>
                  {(r.status === 'processed' || r.status === 'completed') && (
                    <>
                      <span>·</span>
                      <span className="rounded bg-slate-100 dark:bg-white/10 px-1.5 py-0.2 font-medium text-slate-700 dark:text-slate-300">
                        {r.medication_count ?? 0} {(r.medication_count ?? 0) === 1 ? 'med' : 'meds'} · {r.condition_count ?? 0} {(r.condition_count ?? 0) === 1 ? 'condition' : 'conditions'}
                      </span>
                    </>
                  )}
                </div>
              </div>
              {isEmptyFile ? (
                <span className="inline-flex self-start sm:self-auto items-center rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-xs font-semibold text-amber-800 dark:text-amber-300">
                  Warning / Empty (0 B)
                </span>
              ) : (
                <span className={`inline-flex self-start sm:self-auto items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cfg.cls}`}>
                  {cfg.label}
                </span>
              )}
              <div className="flex gap-2 self-start sm:self-auto">
                <button
                  onClick={() => navigate('/dashboard/history')}
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white transition-colors"
                  aria-label="View report"
                >
                  <Eye className="h-4 w-4" />
                </button>
                <button
                  onClick={() => navigate('/dashboard/history')}
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white transition-colors"
                  aria-label="Download report"
                >
                  <Download className="h-4 w-4" />
                </button>
              </div>
            </div>
          )
        })}
      </div>
    )}
  </SectionCard>
)

// ─── 9. Reminders ─────────────────────────────────────────────────────────────

const reminderIcon = {
  medicine: <Pill className="h-4 w-4 text-meditra-600 dark:text-meditra-400" />,
  appointment: <Calendar className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />,
  health_alert: <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-yellow-400" />,
}

const RemindersSection = ({ health }: { health: FullDashboardData }) => {
  const [completedIds, setCompletedIds] = React.useState<Record<string, boolean>>({})

  const toggleComplete = (id: string) => {
    setCompletedIds((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  return (
    <SectionCard
      title="Upcoming Reminders"
      subtitle={health.reminders.length > 0 ? `${health.reminders.length} scheduled reminders` : undefined}
      icon={<Bell className="h-4 w-4" />}
      delay={0.35}
    >
      {health.reminders.length === 0 ? (
        <EmptyState
          icon={<Bell className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
          title="No reminders"
          description="Medicine and appointment reminders will appear here."
        />
      ) : (
        <div className="space-y-2.5">
          {health.reminders.map((r) => {
            const isDone = completedIds[r.id] ?? r.completed
            return (
              <div
                key={r.id}
                onClick={() => toggleComplete(r.id)}
                className={`group flex items-start gap-3 rounded-xl border border-slate-200/80 dark:border-slate-800 p-4 transition-all cursor-pointer hover:border-slate-300 dark:hover:border-slate-700 ${
                  isDone
                    ? 'opacity-60 bg-slate-100/50 dark:bg-slate-900/40'
                    : 'bg-slate-50/70 dark:bg-slate-800/30 hover:bg-slate-100/80 dark:hover:bg-slate-800/50'
                }`}
              >
                <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-slate-100 dark:bg-slate-800 shadow-xs">
                  {reminderIcon[r.type] ?? <Bell className="h-4 w-4 text-slate-500 dark:text-slate-400" />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <p
                      className={`text-sm font-semibold transition-colors ${
                        isDone ? 'line-through text-slate-400 dark:text-slate-500' : 'text-slate-900 dark:text-white'
                      }`}
                    >
                      {r.title}
                    </p>
                    <span
                      className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                        r.type === 'medicine'
                          ? 'bg-blue-500/10 text-blue-700 dark:text-blue-300'
                          : r.type === 'appointment'
                            ? 'bg-purple-500/10 text-purple-700 dark:text-purple-300'
                            : 'bg-amber-500/10 text-amber-700 dark:text-amber-300'
                      }`}
                    >
                      {r.type.replace('_', ' ')}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400 mt-1 leading-relaxed">{r.description}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5 flex items-center gap-1.5">
                    <Clock className="h-3 w-3 text-slate-400" />
                    <span>{formatDate(r.due_at)}</span>
                  </p>
                </div>
                <div className="mt-0.5">
                  <div
                    className={`flex h-5 w-5 items-center justify-center rounded-md border transition-colors ${
                      isDone
                        ? 'border-emerald-500 bg-emerald-500 text-white'
                        : 'border-slate-300 dark:border-slate-600 group-hover:border-slate-400'
                    }`}
                  >
                    {isDone && <CheckCircle2 className="h-3.5 w-3.5" />}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </SectionCard>
  )
}

// ─── 10. AI Assistant Card ────────────────────────────────────────────────────

const AIAssistantCard = ({ navigate }: { navigate: (to: string) => void }) => (
  <motion.div
    initial={{ opacity: 0, y: 16 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.45, delay: 0.25 }}
    className="relative overflow-hidden rounded-2xl border border-sky-200/80 dark:border-meditra-500/30 bg-gradient-to-br from-sky-50 via-white to-sky-50/50 dark:from-meditra-500/15 dark:via-cyan-500/5 dark:to-transparent p-6 shadow-sm transition-colors"
  >
    <div className="absolute -right-8 -bottom-8 h-40 w-40 rounded-full bg-meditra-500/10 blur-3xl pointer-events-none" />
    <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-meditra-500 to-cyan-400 text-white shadow-md shadow-meditra-500/20">
          <Bot className="h-7 w-7" />
        </div>
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white">MediTra AI Clinical Assistant</h3>
          <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-400">
            Ask questions about your health, prescriptions, drug interactions, or lab results.
          </p>
        </div>
      </div>
      <Button
        onClick={() => navigate('/dashboard/chat')}
        className="shrink-0 gap-2 bg-primary text-primary-foreground font-semibold shadow-xs hover:opacity-95"
      >
        <Bot className="h-4 w-4" />
        Open AI Chat
        <ChevronRight className="h-4 w-4" />
      </Button>
    </div>
  </motion.div>
)

// ─── Loading Skeleton ─────────────────────────────────────────────────────────

const DashboardSkeleton = () => (
  <div className="p-6 space-y-8 max-w-7xl mx-auto">
    <div className="h-32 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/60" />
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {[1, 2, 3, 4].map((i) => <StatSkeleton key={i} />)}
    </div>
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-6">
        <CardSkeleton rows={4} />
        <CardSkeleton rows={3} />
      </div>
      <div className="space-y-6">
        <CardSkeleton rows={5} />
        <CardSkeleton rows={3} />
      </div>
    </div>
    <CardSkeleton rows={4} />
    <CardSkeleton rows={6} />
  </div>
)

// ─── Main Dashboard ───────────────────────────────────────────────────────────

const DashboardHome = () => {
  const navigate = useNavigate()

  const {
    data: dashData,
    isLoading: dashLoading,
    isError: dashError,
    error: dashErr,
    refetch,
  } = useQuery<DashboardResponse>({
    queryKey: ['dashboard'],
    queryFn: fetchDashboard,
    staleTime: 30_000,
    gcTime: 1000 * 60 * 5,
    retry: 1,
    refetchInterval: (query) => {
      const data = query.state.data as DashboardResponse | undefined
      const hasProcessing = data?.recent_reports?.some(
        (r) => r.status === 'processing' || r.status === 'pending'
      )
      return hasProcessing ? 10_000 : false
    },
  })

  // Real patient clinical health data synthesized from medical reports & records
  const {
    data: healthData,
    isLoading: healthLoading,
  } = useQuery<FullDashboardData>({
    queryKey: ['dashboard-full'],
    queryFn: fetchFullDashboard,
    staleTime: 30_000,
    gcTime: 1000 * 60 * 5,
    retry: 2,
  })

  // 2-Hop Clinical Knowledge Graph
  const {
    data: kgData,
    isLoading: kgLoading,
    refetch: refetchKg,
  } = useQuery<KnowledgeGraphData>({
    queryKey: ['dashboard-knowledge-graph'],
    queryFn: fetchKnowledgeGraph,
    staleTime: 60_000,
    gcTime: 1000 * 60 * 10,
    retry: 1,
  })

  const health: FullDashboardData = healthData || emptyFullDashboard()

  if (dashLoading || healthLoading) return <DashboardSkeleton />

  if (dashError || !dashData) {
    return (
      <div className="p-6 max-w-4xl mx-auto">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center space-y-4 shadow-sm">
          <AlertTriangle className="h-10 w-10 text-rose-500 mx-auto" />
          <h2 className="text-xl font-semibold text-slate-900 dark:text-white">Unable to load dashboard</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">{(dashErr as Error)?.message ?? 'An unexpected error occurred.'}</p>
          <Button variant="outline" onClick={() => refetch()} className="gap-2 border-slate-200 dark:border-slate-700">
            <RefreshCw className="h-4 w-4" /> Retry
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 max-w-7xl mx-auto pb-12 text-slate-900 dark:text-slate-100">
      {/* 1. Welcome Card */}
      <WelcomeCard data={dashData} />

      {/* 2. Health Summary Stats (4 KPI Cards) */}
      <HealthSummaryStats data={dashData} health={health} />

      {/* 10. AI Assistant Banner */}
      <AIAssistantCard navigate={navigate} />

      {/* Main grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left 2/3 */}
        <div className="space-y-6 lg:col-span-2">
          <ConditionsSection health={health} />
          <MedicationsSection health={health} />
          <MedicationSafetySection health={health} />
          <ClinicalRecommendationsSection health={health} />
        </div>

        {/* Right 1/3 */}
        <div className="space-y-6">
          <RecentReportsSection data={dashData} navigate={navigate} />
          <RemindersSection health={health} />

          {/* Upload CTA if no reports */}
          {dashData.recent_reports.length === 0 && (
            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.5 }}
              className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 bg-slate-50/80 dark:bg-slate-800/20 p-6 text-center space-y-3"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-meditra-500/10 text-meditra-600 dark:text-meditra-400 mx-auto">
                <Upload className="h-6 w-6" />
              </div>
              <p className="text-sm font-semibold text-slate-900 dark:text-white">Upload your first report</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">PDF, JPG, PNG · max 20 MB</p>
              <Button size="sm" onClick={() => navigate('/dashboard/upload')} className="w-full bg-primary text-primary-foreground font-semibold">
                <Upload className="mr-2 h-4 w-4" /> Upload Report
              </Button>
            </motion.div>
          )}
        </div>
      </div>

      {/* 7. Lab Charts — full width */}
      <LabResultsSection health={health} />

      {/* 8. Patient 2-Hop Clinical Knowledge Graph Explorer */}
      {kgData && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white tracking-tight">
              Clinical Provenance & Knowledge Graph
            </h2>
            <button
              onClick={() => navigate('/dashboard/history')}
              className="text-xs font-semibold text-meditra-600 dark:text-meditra-400 hover:underline flex items-center gap-1"
            >
              Open History & Graph <ChevronRight className="h-3 w-3" />
            </button>
          </div>
          <KnowledgeGraphExplorer
            data={kgData}
            onRefresh={refetchKg}
            isLoading={kgLoading}
          />
        </div>
      )}
    </div>
  )
}

export default DashboardHome
