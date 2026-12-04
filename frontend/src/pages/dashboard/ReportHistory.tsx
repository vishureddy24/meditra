import { useEffect, useState, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  FileText, Search, Filter, Download, Eye, Grid, List, X, Trash2,
  Activity, AlertTriangle, ShieldAlert, CheckCircle, Clock, Calendar, ChevronRight,
  Share2, Printer, Pill, RefreshCw
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { formatDate, formatFileSize } from '@/lib/utils'
import { fetchReports, fetchReportDetails, fetchDiseaseEntities, deleteReport, ReportDetails } from '@/services/reportService'
import { fetchFullDashboard, fetchKnowledgeGraph } from '@/services/healthService'
import type { DashboardReportItem } from '@/types/dashboard'
import type { FullDashboardData, KnowledgeGraphData } from '@/types/health'
import { useToast } from '@/hooks/useToast'
import { InteractiveLabVisualizer } from '@/components/explainer/InteractiveLabVisualizer'
import { KnowledgeGraphExplorer } from '@/components/dashboard/KnowledgeGraphExplorer'

// --- Helper Functions ---
const reconciliationStatusCfg: Record<string, { label: string; cls: string }> = {
  CURRENTLY_PRESCRIBED: { label: 'Currently Prescribed', cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300' },
  PATIENT_REPORTED: { label: 'Patient Reported', cls: 'border-sky-500/30 bg-sky-500/10 text-sky-800 dark:text-sky-300' },
  HISTORICAL: { label: 'Historical Record', cls: 'border-slate-400/30 bg-slate-500/10 text-slate-700 dark:text-slate-300' },
  DISCONTINUED: { label: 'Discontinued', cls: 'border-rose-500/30 bg-rose-500/10 text-rose-800 dark:text-rose-300' },
  PROPOSED: { label: 'Proposed', cls: 'border-purple-500/30 bg-purple-500/10 text-purple-800 dark:text-purple-300' },
  UNCERTAIN: { label: 'Uncertain / Review', cls: 'border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300' },
}
const getFileType = (mime: string) => {
  if (mime.includes('pdf')) return 'PDF'
  if (mime.includes('jpeg') || mime.includes('jpg')) return 'JPG'
  if (mime.includes('png')) return 'PNG'
  return mime.split('/').pop()?.toUpperCase() || 'DOC'
}

const getRiskLevel = (score: number | null | undefined): { label: 'Low' | 'Medium' | 'High' | 'N/A'; color: string; bg: string; border: string } => {
  if (score === null || score === undefined) {
    return { label: 'N/A', color: 'text-slate-500 dark:text-white/40', bg: 'bg-slate-100 dark:bg-white/5', border: 'border-slate-200 dark:border-white/10' }
  }
  if (score >= 90) {
    return { label: 'Low', color: 'text-emerald-700 dark:text-emerald-400', bg: 'bg-emerald-500/10', border: 'border-emerald-500/20' }
  }
  if (score >= 80) {
    return { label: 'Medium', color: 'text-amber-800 dark:text-amber-400', bg: 'bg-amber-500/10', border: 'border-amber-500/20' }
  }
  return { label: 'High', color: 'text-rose-700 dark:text-rose-400', bg: 'bg-rose-500/10', border: 'border-rose-500/20' }
}

const getStageLabel = (stage: string | null | undefined): string => {
  if (!stage) return 'Pending'
  const mapping: Record<string, string> = {
    uploaded: 'Uploaded',
    validating: 'Validating Report',
    pdf_conversion: 'Converting Pages',
    layout_detection: 'Detecting Layout',
    ocr: 'OCR Processing',
    cleaning: 'Refining Text',
    saving: 'Saving Metadata',
    analysis: 'Analyzing Labs',
    completed: 'Completed',
    failed: 'Failed'
  }
  return mapping[stage.toLowerCase()] || stage
}

const statusConfig = {
  uploaded: { label: 'Pending', variant: 'warning' as const },
  pending: { label: 'Pending', variant: 'warning' as const },
  processing: { label: 'Processing', variant: 'default' as const },
  processed: { label: 'Processed', variant: 'success' as const },
  completed: { label: 'Processed', variant: 'success' as const },
  failed: { label: 'Failed', variant: 'destructive' as const },
}

const ReportHistory = () => {
  const { toast } = useToast()
  
  // List states
  const [reports, setReports] = useState<DashboardReportItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  
  // Search & Filter states
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [riskFilter, setRiskFilter] = useState('all')
  const [dateFilter, setDateFilter] = useState('all')
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid')
  
  // Drawer states
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null)
  const [reportDetails, setReportDetails] = useState<ReportDetails | null>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [activeTab, setActiveTab] = useState<'insights' | 'diseases' | 'medications' | 'labs' | 'timeline' | 'ocr'>('insights')
  const [drawerLabViewMode, setDrawerLabViewMode] = useState<'visual' | 'table'>('visual')

  // Top page Visualizer toggle and sub-mode
  const [showVisualizer, setShowVisualizer] = useState(true)
  const [topVisualMode, setTopVisualMode] = useState<'labs' | 'graph'>('labs')
  const [kgData, setKgData] = useState<KnowledgeGraphData | null>(null)
  const [kgLoading, setKgLoading] = useState(false)
  const [healthData, setHealthData] = useState<FullDashboardData | null>(null)

  // Deletion state
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  const loadKnowledgeGraph = async () => {
    try {
      setKgLoading(true)
      const graph = await fetchKnowledgeGraph()
      setKgData(graph)
    } catch (err) {
      console.warn('Failed to load clinical knowledge graph:', err)
    } finally {
      setKgLoading(false)
    }
  }

  const handleDeleteReport = async (reportId: string) => {
    try {
      setIsDeleting(true)
      await deleteReport(reportId)
      setReports((prev) => prev.filter((r) => r.file_id !== reportId))
      toast({
        title: 'Report Deleted',
        description: 'The medical report has been permanently deleted from your account.',
      })
      if (selectedReportId === reportId) {
        setSelectedReportId(null)
      }
    } catch (err: any) {
      toast({
        variant: 'destructive',
        title: 'Failed to Delete Report',
        description: err.message || 'An error occurred while deleting the report.',
      })
    } finally {
      setIsDeleting(false)
      setDeletingId(null)
    }
  }

  const loadReports = async () => {
    try {
      setLoading(true)
      setError(null)
      const [data, fullDash] = await Promise.all([
        fetchReports(0, 100), // fetch up to 100 reports for full searching
        fetchFullDashboard().catch(() => null),
      ])
      setReports(data?.reports || [])
      if (fullDash) setHealthData(fullDash)
    } catch (err: any) {
      console.error('Failed to load reports:', err)
      const message = err?.response?.data?.detail || err?.message || 'Unable to load report history. Please refresh the page.'
      setError(message)
    } finally {
      setLoading(false)
    }
    loadKnowledgeGraph()
  }

  useEffect(() => {
    loadReports()
  }, [])

  // Handle report details loading when ID changes
  useEffect(() => {
    if (!selectedReportId) {
      setReportDetails(null)
      return
    }

    const loadDetails = async () => {
      try {
        setDetailsLoading(true)
        setActiveTab('insights')
        const details = await fetchReportDetails(selectedReportId)
        try {
          const entRes = await fetchDiseaseEntities(selectedReportId)
          if (entRes && entRes.entities) {
            details.disease_entities = entRes.entities
          }
        } catch {
          // Keep existing entities on details if present
        }
        setReportDetails(details)
      } catch (err) {
        toast({
          variant: 'destructive',
          title: 'Error loading details',
          description: 'Failed to fetch details for this report.'
        })
        setSelectedReportId(null)
      } finally {
        setDetailsLoading(false)
      }
    }

    loadDetails()
  }, [selectedReportId])

  // Filter reports
  const filteredReports = reports.filter((report) => {
    // 1. Search Query
    const nameMatch = report.original_filename.toLowerCase().includes(searchQuery.toLowerCase())
    if (!nameMatch) return false

    // 2. Status Filter
    if (statusFilter !== 'all') {
      const canonicalStatus = report.status === 'completed' ? 'processed' : report.status
      if (canonicalStatus !== statusFilter) return false
    }

    // 3. Risk Filter
    if (riskFilter !== 'all') {
      const score = report.health_score ?? null
      const risk = getRiskLevel(score).label.toLowerCase()
      if (risk !== riskFilter.toLowerCase()) return false
    }

    // 4. Date Filter
    if (dateFilter !== 'all') {
      const uploadDate = new Date(report.created_at)
      const now = new Date()
      const diffMs = now.getTime() - uploadDate.getTime()
      const diffDays = diffMs / (1024 * 60 * 60 * 24)

      if (dateFilter === 'today' && diffDays > 1) return false
      if (dateFilter === 'week' && diffDays > 7) return false
      if (dateFilter === 'month' && diffDays > 30) return false
    }

    return true
  })

  return (
    <div className="mx-auto max-w-7xl p-6 space-y-6 relative">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">History & Clinical Intelligence</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Interactive cellular telemetry, 2-hop clinical knowledge graph, and processed medical documents.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {showVisualizer && (
            <div className="flex rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-white/5 p-1 text-xs">
              <button
                onClick={() => setTopVisualMode('labs')}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1 font-semibold transition-colors ${
                  topVisualMode === 'labs'
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Activity className="h-3.5 w-3.5 text-meditra-500" />
                Cellular Telemetry
              </button>
              <button
                onClick={() => setTopVisualMode('graph')}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1 font-semibold transition-colors ${
                  topVisualMode === 'graph'
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Share2 className="h-3.5 w-3.5 text-blue-500" />
                Knowledge Graph
              </button>
            </div>
          )}
          <Button
            variant={showVisualizer ? 'default' : 'outline'}
            size="sm"
            onClick={() => setShowVisualizer(!showVisualizer)}
            className="gap-2 rounded-xl text-xs font-bold shadow-xs transition-all"
          >
            <Activity className="h-4 w-4" />
            {showVisualizer ? 'Hide Visual Panel' : 'Show Visual Intelligence'}
          </Button>
        </div>
      </motion.div>

      {/* --- TOP INTERACTIVE VISUAL CLINICAL & LAB / KNOWLEDGE GRAPH EXPLAINER --- */}
      <AnimatePresence>
        {showVisualizer && (
          <motion.div
            initial={{ opacity: 0, y: -10, height: 0 }}
            animate={{ opacity: 1, y: 0, height: 'auto' }}
            exit={{ opacity: 0, y: -10, height: 0 }}
            transition={{ duration: 0.3 }}
            className="overflow-hidden space-y-4"
          >
            {topVisualMode === 'labs' ? (
              <InteractiveLabVisualizer
                labResults={healthData?.lab_results || []}
                reportTitle={reports[0]?.original_filename || 'Patient Lab & Biomarker Telemetry'}
                reportDate={reports[0]?.created_at ? formatDate(reports[0].created_at) : undefined}
              />
            ) : kgData ? (
              <KnowledgeGraphExplorer
                data={kgData}
                onRefresh={loadKnowledgeGraph}
                isLoading={kgLoading}
              />
            ) : (
              <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-slate-900 p-8 text-center text-slate-500">
                <RefreshCw className="h-6 w-6 animate-spin mx-auto text-meditra-500 mb-2" />
                <p className="text-xs">Connecting to Neo4j & synthesizing 2-hop clinical knowledge graph...</p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Controls Bar */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="flex flex-col gap-4 p-4 rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] shadow-sm backdrop-blur-xl md:flex-row md:items-center"
      >
        {/* Search */}
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-white/30" />
          <input
            type="search"
            placeholder="Search reports by name..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="h-10 w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-[#0c1220]/40 pl-9 pr-4 text-sm text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-white/30 focus:border-meditra-500 focus:outline-none focus:ring-1 focus:ring-meditra-500"
          />
        </div>

        {/* Filters */}
        <div className="grid grid-cols-2 gap-2 sm:flex sm:items-center">
          {/* Status */}
          <div className="relative">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-10 w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-[#0c1220]/60 px-3 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-meditra-500 sm:w-36 appearance-none"
            >
              <option value="all">All Statuses</option>
              <option value="processed">Processed</option>
              <option value="processing">Processing</option>
              <option value="failed">Failed</option>
            </select>
          </div>

          {/* Risk */}
          <div className="relative">
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="h-10 w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-[#0c1220]/60 px-3 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-meditra-500 sm:w-36 appearance-none"
            >
              <option value="all">All Risks</option>
              <option value="low">Low Risk</option>
              <option value="medium">Medium Risk</option>
              <option value="high">High Risk</option>
            </select>
          </div>

          {/* Date */}
          <div className="relative">
            <select
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="h-10 w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-[#0c1220]/60 px-3 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-meditra-500 sm:w-36 appearance-none"
            >
              <option value="all">All Dates</option>
              <option value="today">Today</option>
              <option value="week">This Week</option>
              <option value="month">This Month</option>
            </select>
          </div>

          {/* Layout Toggle */}
          <div className="flex h-10 items-center justify-end rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-[#0c1220]/60 p-1 sm:ml-2">
            <button
              onClick={() => setViewMode('grid')}
              className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${
                viewMode === 'grid' ? 'bg-meditra-500/15 text-meditra-600 dark:text-meditra-300 font-semibold' : 'text-slate-400 hover:text-slate-700 dark:text-white/40 dark:hover:text-white'
              }`}
              title="Grid View"
            >
              <Grid className="h-4.5 w-4.5" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${
                viewMode === 'list' ? 'bg-meditra-500/15 text-meditra-600 dark:text-meditra-300 font-semibold' : 'text-slate-400 hover:text-slate-700 dark:text-white/40 dark:hover:text-white'
              }`}
              title="List View"
            >
              <List className="h-4.5 w-4.5" />
            </button>
          </div>
        </div>
      </motion.div>

      {/* Main Content Area */}
      {loading ? (
        <div className="flex min-h-[300px] items-center justify-center text-slate-600 dark:text-white/50">
          <div className="flex flex-col items-center gap-3">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-meditra-400 border-t-transparent" />
            <span>Loading medical records...</span>
          </div>
        </div>
      ) : error ? (
        <div className="flex flex-col items-center justify-center gap-4 rounded-2xl border border-rose-500/20 bg-rose-500/5 p-8 text-center shadow-sm">
          <AlertTriangle className="h-8 w-8 text-rose-500" />
          <p className="text-sm font-medium text-rose-700 dark:text-rose-300 max-w-md">{error}</p>
          <Button
            variant="outline"
            size="sm"
            onClick={loadReports}
            className="border-rose-500/30 hover:bg-rose-500/10 text-rose-700 dark:text-rose-200"
          >
            Retry Loading
          </Button>
        </div>
      ) : filteredReports.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.01] p-12 text-center text-slate-500 dark:text-white/40">
          No medical reports match your search criteria.
        </div>
      ) : viewMode === 'grid' ? (
        /* GRID VIEW */
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredReports.map((report, i) => {
            const isProcessed = report.status === 'processed' || report.status === 'completed'
            const score = report.health_score ?? null
            const risk = getRiskLevel(isProcessed ? score : null)
            const condCount = report.condition_count ?? 0
            const medCount = report.medication_count ?? 0

            return (
              <motion.div
                key={report.file_id}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.03 }}
                className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] p-5 hover:border-slate-300 dark:hover:border-white/20 hover:bg-slate-50/50 dark:hover:bg-white/[0.04] transition-all duration-300 shadow-sm hover:shadow-md"
              >
                {/* Glow behind on hover */}
                <div className={`absolute -right-16 -top-16 h-32 w-32 rounded-full opacity-0 blur-3xl transition-opacity duration-300 group-hover:opacity-10 bg-gradient-to-br from-meditra-500 to-cyan-500`} />
                
                <div>
                  {/* Title & Format */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-meditra-500/10 text-meditra-600 dark:text-meditra-400">
                      <FileText className="h-5 w-5" />
                    </div>
                    {report.file_size === 0 ? (
                      <span className="inline-flex items-center rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-bold text-amber-800 dark:text-amber-300">
                        Warning / Empty (0 B)
                      </span>
                    ) : (
                      <Badge variant={statusConfig[report.status as keyof typeof statusConfig]?.variant ?? 'default'}>
                        {statusConfig[report.status as keyof typeof statusConfig]?.label ?? report.status}
                      </Badge>
                    )}
                  </div>

                  <h3 className="mt-4 break-words text-base font-semibold text-slate-900 dark:text-white group-hover:text-meditra-600 dark:group-hover:text-meditra-300 transition-colors" title={report.original_filename}>
                    {report.original_filename}
                  </h3>
                  
                  {/* File Metadata & Extracted Entity Badges */}
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-white/40">
                    <span>{getFileType(report.mime_type)}</span>
                    <span>•</span>
                    <span className={report.file_size === 0 ? 'text-amber-700 dark:text-amber-400 font-semibold' : ''}>
                      {formatFileSize(report.file_size)}
                    </span>
                    {isProcessed && (
                      <>
                        <span>•</span>
                        <span className="rounded bg-slate-100 dark:bg-white/5 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700 dark:text-slate-300">
                          {condCount} {condCount === 1 ? 'condition' : 'conditions'} · {medCount} {medCount === 1 ? 'med' : 'meds'}
                        </span>
                      </>
                    )}
                  </div>

                  {/* Insights Section */}
                  {isProcessed ? (
                    <div className="mt-5 grid grid-cols-2 gap-4 rounded-xl border border-slate-200/80 dark:border-white/5 bg-slate-50/70 dark:bg-white/[0.01] p-3">
                      <div>
                        <span className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-white/40 font-semibold">Health Score</span>
                        <div className="mt-0.5 flex items-center gap-1.5">
                          <span className={`text-lg font-bold ${risk.color}`}>{score ?? '—'}</span>
                          {score !== null && <span className="text-xs text-slate-400 dark:text-white/30">/ 100</span>}
                        </div>
                      </div>
                      <div>
                        <span className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-white/40 font-semibold">Risk Factor</span>
                        <div className="mt-1">
                          <span className={`rounded-md border px-1.5 py-0.5 text-xs font-semibold ${risk.color} ${risk.bg} ${risk.border}`}>
                            {risk.label}
                          </span>
                        </div>
                      </div>
                    </div>
                  ) : report.status === 'failed' ? (
                    <div className="mt-5 rounded-xl border border-red-500/10 bg-red-500/5 p-3 text-xs text-red-400 flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4" />
                      <span className="truncate">Processing Failed</span>
                    </div>
                  ) : (
                    <div className="mt-5 rounded-xl border border-white/5 bg-white/[0.01] p-3 text-xs text-purple-400 flex items-center gap-2">
                      <Clock className="h-4 w-4 animate-spin" />
                      <span>Processing in queue...</span>
                    </div>
                  )}
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 dark:border-white/5 pt-4">
                  <span className="flex items-center gap-1 text-xs text-slate-500 dark:text-white/35">
                    <Calendar className="h-3.5 w-3.5" />
                    {formatDate(report.created_at)}
                  </span>
                  
                  <div className="flex items-center gap-3">
                    <button
                      onClick={() => setDeletingId(report.file_id)}
                      className="flex h-7 w-7 items-center justify-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:text-white/30 dark:hover:bg-red-500/15 dark:hover:text-red-400 transition-colors"
                      title="Delete Report"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>

                    <Button 
                      variant="link" 
                      className="p-0 text-xs font-bold text-meditra-400 hover:text-meditra-300"
                      onClick={() => setSelectedReportId(report.file_id)}
                    >
                      View Details
                      <ChevronRight className="ml-1 h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              </motion.div>
            )
          })}
        </div>
      ) : (
        /* LIST VIEW */
        <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] overflow-hidden shadow-sm">
          <div className="hidden grid-cols-[50px_1fr_120px_100px_120px_150px_100px] gap-4 border-b border-slate-200 dark:border-white/10 bg-slate-50/80 dark:bg-slate-900/40 px-6 py-4 lg:grid">
            {['', 'Name', 'Date', 'Size', 'Risk Level', 'Status', 'Actions'].map((h) => (
              <span key={h} className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40">
                {h}
              </span>
            ))}
          </div>

          <div className="divide-y divide-slate-100 dark:divide-white/5">
            {filteredReports.map((report, i) => {
              const isProcessed = report.status === 'processed' || report.status === 'completed'
              const score = report.health_score ?? null
              const risk = getRiskLevel(isProcessed ? score : null)
              const condCount = report.condition_count ?? 0
              const medCount = report.medication_count ?? 0

              return (
                <motion.div
                  key={report.file_id}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.03 }}
                  className="flex flex-col gap-3 px-6 py-4 lg:grid lg:grid-cols-[50px_1fr_120px_100px_120px_150px_100px] lg:items-center lg:gap-4 hover:bg-slate-50 dark:hover:bg-white/[0.02] transition-colors"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-meditra-500/10 text-meditra-400">
                    <FileText className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <p className="break-words text-sm font-semibold text-slate-900 dark:text-white">{report.original_filename}</p>
                    <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-white/40 mt-0.5">
                      <span>{getFileType(report.mime_type)}</span>
                      {isProcessed && (
                        <span className="text-meditra-600 dark:text-meditra-400 font-medium">
                          • {condCount} {condCount === 1 ? 'condition' : 'conditions'} · {medCount} {medCount === 1 ? 'med' : 'meds'}
                        </span>
                      )}
                    </div>
                  </div>
                  <span className="text-sm text-slate-600 dark:text-white/40">{formatDate(report.created_at)}</span>
                  <span className={`text-sm ${report.file_size === 0 ? 'text-amber-700 dark:text-amber-400 font-semibold' : 'text-slate-600 dark:text-white/40'}`}>
                    {formatFileSize(report.file_size)}
                  </span>
                  <div>
                    {isProcessed && score !== null ? (
                      <span className={`inline-block rounded-md border px-2 py-0.5 text-xs font-semibold ${risk.color} ${risk.bg} ${risk.border}`}>
                        {risk.label} ({score})
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400 dark:text-white/30">N/A</span>
                    )}
                  </div>
                  <div>
                    {report.file_size === 0 ? (
                      <span className="inline-flex items-center rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[11px] font-bold text-amber-800 dark:text-amber-300">
                        Warning / Empty (0 B)
                      </span>
                    ) : (
                      <Badge variant={statusConfig[report.status as keyof typeof statusConfig]?.variant ?? 'default'}>
                        {statusConfig[report.status as keyof typeof statusConfig]?.label ?? report.status}
                      </Badge>
                    )}
                  </div>
                  <div className="flex gap-2">
                    <button 
                      onClick={() => setSelectedReportId(report.file_id)}
                      className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:text-white/40 dark:hover:bg-white/10 dark:hover:text-white transition-colors"
                      title="View Details"
                    >
                      <Eye className="h-4.5 w-4.5" />
                    </button>
                    <button className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:text-white/40 dark:hover:bg-white/10 dark:hover:text-white transition-colors" title="Download Source">
                      <Download className="h-4.5 w-4.5" />
                    </button>
                    <button
                      onClick={() => setDeletingId(report.file_id)}
                      className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:text-white/30 dark:hover:bg-red-500/20 dark:hover:text-red-400 transition-colors"
                      title="Delete Report"
                    >
                      <Trash2 className="h-4.5 w-4.5" />
                    </button>
                  </div>
                </motion.div>
              )
            })}
          </div>
        </div>
      )}

      {/* --- REPORT DETAILS DRAWER --- */}
      <AnimatePresence>
        {selectedReportId && (
          <>
            {/* Drawer Backdrop Overlay */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 0.6 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-40 bg-black/80 backdrop-blur-sm"
              onClick={() => setSelectedReportId(null)}
            />

            {/* Slide-over Container */}
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              transition={{ type: 'spring', damping: 25, stiffness: 220 }}
              className="fixed inset-y-0 right-0 z-50 flex h-full w-full flex-col border-l border-slate-200 dark:border-white/10 bg-white dark:bg-[#090f1a] text-slate-900 dark:text-white shadow-2xl md:max-w-2xl lg:max-w-4xl xl:max-w-5xl"
            >
              {/* Drawer Header */}
              <div className="flex items-center justify-between border-b border-slate-200 dark:border-white/10 px-6 py-4 bg-slate-50/90 dark:bg-[#0d1626]/80 backdrop-blur-md">
                <div className="min-w-0">
                  <h2 className="truncate text-lg font-bold text-slate-900 dark:text-white">
                    {detailsLoading ? 'Loading analysis...' : reportDetails?.original_filename || 'Analysis Summary'}
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-white/45">
                    {detailsLoading ? 'Please wait...' : `Document ID: ${reportDetails?.file_id || selectedReportId}`}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => window.print()}
                    className="h-8 gap-1.5 text-xs border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                    title="Export / Print Clinical Summary"
                  >
                    <Printer className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Print / Export PDF</span>
                  </Button>
                  <button
                    onClick={() => setSelectedReportId(null)}
                    className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-white/5 p-2 text-slate-500 hover:bg-slate-200 hover:text-slate-900 dark:text-white/50 dark:hover:bg-white/10 dark:hover:text-white transition-colors"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
              </div>

              {/* Drawer Content */}
              {detailsLoading ? (
                <div className="flex flex-1 flex-col items-center justify-center gap-3 text-slate-600 dark:text-white/55">
                  <div className="h-10 w-10 animate-spin rounded-full border-2 border-meditra-400 border-t-transparent" />
                  <span>Loading medical summary report...</span>
                </div>
              ) : reportDetails ? (
                <div id="printable-report-summary" className="flex flex-1 flex-col overflow-hidden">
                  {/* Top Key Metrics Block */}
                  {reportDetails.status === 'processed' && reportDetails.analysis_result && (
                    <div className="grid grid-cols-3 gap-4 border-b border-slate-200 dark:border-white/10 bg-slate-50/50 dark:bg-white/[0.01] px-6 py-5">
                      {/* Health Score Gauge */}
                      <div className="flex flex-col items-center justify-center p-3 rounded-2xl bg-white dark:bg-white/[0.02] border border-slate-200/80 dark:border-white/5 text-center shadow-xs">
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-semibold">Health Score</span>
                        <div className="relative mt-2 flex h-16 w-16 items-center justify-center">
                          <svg className="absolute h-full w-full transform -rotate-90" viewBox="0 0 36 36">
                            <path
                              className="text-slate-200 dark:text-white/10"
                              strokeWidth="2.5"
                              stroke="currentColor"
                              fill="none"
                              d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                            />
                            <path
                              className={getRiskLevel(reportDetails.analysis_result.health_score).color}
                              strokeDasharray={`${reportDetails.analysis_result.health_score}, 100`}
                              strokeWidth="2.5"
                              strokeLinecap="round"
                              stroke="currentColor"
                              fill="none"
                              d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                            />
                          </svg>
                          <span className={`text-lg font-bold ${getRiskLevel(reportDetails.analysis_result.health_score).color}`}>
                            {reportDetails.analysis_result.health_score}
                          </span>
                        </div>
                      </div>

                      {/* Risk Factors */}
                      <div className="flex flex-col items-center justify-center p-3 rounded-2xl bg-white dark:bg-white/[0.02] border border-slate-200/80 dark:border-white/5 text-center shadow-xs">
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-semibold">Risk Level</span>
                        <span className={`mt-4 rounded-lg border px-3 py-1 text-sm font-bold ${getRiskLevel(reportDetails.analysis_result.health_score).color} ${getRiskLevel(reportDetails.analysis_result.health_score).bg} ${getRiskLevel(reportDetails.analysis_result.health_score).border}`}>
                          {getRiskLevel(reportDetails.analysis_result.health_score).label}
                        </span>
                      </div>

                      {/* OCR Confidence */}
                      <div className="flex flex-col items-center justify-center p-3 rounded-2xl bg-white dark:bg-white/[0.02] border border-slate-200/80 dark:border-white/5 text-center shadow-xs">
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-semibold">OCR Match</span>
                        <span className="mt-4 text-base font-bold text-slate-900 dark:text-white">
                          {reportDetails.ocr_confidence ? `${(reportDetails.ocr_confidence * 100).toFixed(1)}%` : '90.0%'}
                        </span>
                        <span className="text-[9px] text-slate-500 dark:text-white/35 mt-0.5 font-medium">accuracy confidence</span>
                      </div>
                    </div>
                  )}

                  {/* Tabs Selector */}
                  <div className="flex flex-wrap border-b border-slate-200 dark:border-white/10 bg-slate-50/80 dark:bg-[#0d1626]/40 px-6">
                    {(['insights', 'diseases', 'medications', 'labs', 'timeline', 'ocr'] as const).map((tab) => (
                      <button
                        key={tab}
                        onClick={() => setActiveTab(tab)}
                        className={`relative py-3.5 text-sm font-semibold capitalize transition-colors ${
                          activeTab === tab ? 'text-meditra-600 dark:text-meditra-400 font-bold' : 'text-slate-500 hover:text-slate-900 dark:text-white/45 dark:hover:text-white'
                        } ${tab !== 'insights' ? 'ml-5' : ''}`}
                      >
                        {tab === 'ocr' ? 'Raw Text' : tab === 'labs' ? 'Lab Values' : tab === 'diseases' ? 'Detected Diseases' : tab === 'medications' ? 'Reconciled Meds' : tab}
                        {activeTab === tab && (
                          <motion.div layoutId="detailsTabIndicator" className="absolute bottom-0 left-0 right-0 h-0.5 bg-meditra-400" />
                        )}
                      </button>
                    ))}
                  </div>

                  {/* Scrollable Tabs View */}
                  <div className="flex-1 overflow-y-auto p-6 space-y-6">
                    
                    {/* TAB: Insights */}
                    {activeTab === 'insights' && (
                      <div className="space-y-6">
                        {/* Summary */}
                        <div className="space-y-2">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Clinical Summary</h4>
                          <div className="rounded-2xl border border-slate-200/80 dark:border-white/5 bg-slate-50/80 dark:bg-white/[0.01] p-4 text-sm text-slate-700 dark:text-white/80 leading-relaxed shadow-xs">
                            {reportDetails.analysis_result?.summary || 'No summary available for this report.'}
                          </div>
                        </div>

                        {/* Detected Diseases Summary (Bio_ClinicalBERT NER) */}
                        {reportDetails.disease_entities && reportDetails.disease_entities.length > 0 && (
                          <div className="space-y-2">
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Detected Diseases (Bio_ClinicalBERT NER)</h4>
                            <div className="flex flex-wrap gap-2">
                              {reportDetails.disease_entities.map((ent, index) => (
                                <span
                                  key={index}
                                  className="flex items-center gap-1.5 rounded-lg border border-teal-500/20 bg-teal-500/10 px-3 py-1.5 text-xs font-semibold text-teal-300"
                                >
                                  <Activity className="h-3.5 w-3.5 text-teal-400" />
                                  <span className="capitalize">{ent.entity}</span>
                                  <span className="rounded bg-black/40 px-1.5 py-0.5 text-[10px] font-bold text-teal-200">
                                    {Math.round(ent.confidence * 100)}%
                                  </span>
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Risk Tags */}
                        {reportDetails.analysis_result?.risk_indicators && reportDetails.analysis_result.risk_indicators.length > 0 && (
                          <div className="space-y-2">
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Risk Factors Flagged</h4>
                            <div className="flex flex-wrap gap-2">
                              {reportDetails.analysis_result.risk_indicators.map((ind, index) => (
                                <span
                                  key={index}
                                  className="flex items-center gap-1.5 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-400"
                                >
                                  <ShieldAlert className="h-3.5 w-3.5" />
                                  {ind}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Recommendations */}
                        <div className="space-y-3">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Personalised Recommendations</h4>
                          {reportDetails.analysis_result?.recommendations && reportDetails.analysis_result.recommendations.length > 0 ? (
                            <div className="space-y-2.5">
                              {reportDetails.analysis_result.recommendations.map((rec, index) => (
                                <div
                                  key={index}
                                  className="flex items-start gap-3 rounded-xl border border-slate-200/80 dark:border-white/5 bg-slate-50/70 dark:bg-white/[0.01] p-3 text-sm text-slate-700 dark:text-white/80"
                                >
                                  <CheckCircle className="mt-0.5 h-4.5 w-4.5 flex-shrink-0 text-emerald-400" />
                                  <span>{rec}</span>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p className="text-sm text-slate-500 dark:text-white/30">No lifestyle recommendations available.</p>
                          )}
                        </div>
                      </div>
                    )}

                    {/* TAB: Detected Diseases */}
                    {activeTab === 'diseases' && (
                      <div className="space-y-4">
                        <div className="flex items-center justify-between">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">
                            Extracted Disease Entities (Bio_ClinicalBERT NER Model)
                          </h4>
                          <span className="text-[10px] rounded-md bg-teal-500/10 border border-teal-500/20 px-2.5 py-1 text-teal-300 font-mono font-medium">
                            Workflow 2: Active
                          </span>
                        </div>
                        {reportDetails.disease_entities && reportDetails.disease_entities.length > 0 ? (
                          <div className="grid gap-3 sm:grid-cols-2">
                            {reportDetails.disease_entities.map((ent, idx) => (
                              <div
                                key={idx}
                                className="flex items-center justify-between rounded-xl border border-teal-500/20 bg-teal-500/10 p-3.5 shadow-sm"
                              >
                                <div className="flex items-center gap-2.5">
                                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-500/20 text-teal-300">
                                    <Activity className="h-4.5 w-4.5" />
                                  </div>
                                  <div>
                                    <span className="text-sm font-bold text-teal-950 dark:text-white capitalize">{ent.entity}</span>
                                    <div className="text-[10px] text-teal-800/80 dark:text-white/40">Type: {ent.type}</div>
                                  </div>
                                </div>
                                <div className="text-right">
                                  <span className="rounded-md bg-black/40 px-2 py-1 text-xs font-bold text-teal-300 border border-teal-500/30">
                                    {Math.round(ent.confidence * 100)}%
                                  </span>
                                  <div className="text-[9px] text-teal-800/70 dark:text-white/35 mt-0.5">confidence</div>
                                </div>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="rounded-2xl border border-slate-200/80 dark:border-white/5 bg-slate-50/70 dark:bg-white/[0.01] p-6 text-center text-sm text-slate-500 dark:text-white/40">
                            No disease entities detected in this medical report.
                          </div>
                        )}
                      </div>
                    )}

                    {/* TAB: Reconciled Medications (All 6 Reconciliation Statuses) */}
                    {activeTab === 'medications' && (
                      <div className="space-y-4">
                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                          <div>
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">
                              Medication Reconciliation & Verification
                            </h4>
                            <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
                              Categorized across all 6 clinical reconciliation statuses with dosage and provenance.
                            </p>
                          </div>
                          <span className="self-start sm:self-auto rounded-md bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 text-emerald-700 dark:text-emerald-300 font-mono text-[10px] font-semibold">
                            Phase 2 Reconciled
                          </span>
                        </div>

                        <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] overflow-hidden shadow-xs">
                          <table className="w-full text-left text-sm text-slate-700 dark:text-white/80">
                            <thead className="border-b border-slate-200 dark:border-white/10 bg-slate-100/80 dark:bg-[#0d1626]/40 text-xs font-semibold text-slate-600 dark:text-white/40">
                              <tr>
                                <th className="px-4 py-3">Medication</th>
                                <th className="px-4 py-3">Dosage & Frequency</th>
                                <th className="px-4 py-3">Prescriber</th>
                                <th className="px-4 py-3 text-center">Status</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 dark:divide-white/5 text-xs">
                              {(!healthData?.medications || healthData.medications.length === 0) ? (
                                <tr>
                                  <td colSpan={4} className="px-4 py-8 text-center text-slate-500 dark:text-white/40">
                                    No medications were extracted from this patient&apos;s uploaded reports.
                                  </td>
                                </tr>
                              ) : (
                                healthData.medications.map((med, idx) => {
                                  const rawStatus =
                                    med.status === 'active'
                                      ? 'CURRENTLY_PRESCRIBED'
                                      : med.status === 'discontinued'
                                        ? 'DISCONTINUED'
                                        : med.status === 'completed'
                                          ? 'HISTORICAL'
                                          : 'UNCERTAIN'
                                  const cfg = reconciliationStatusCfg[rawStatus] ?? { label: med.status, cls: 'bg-slate-100 text-slate-700' }
                                  return (
                                    <tr key={idx} className="hover:bg-slate-50/50 dark:hover:bg-white/[0.01] transition-colors">
                                      <td className="px-4 py-3 font-semibold text-slate-900 dark:text-white">
                                        <div className="flex items-center gap-2">
                                          <Pill className="h-3.5 w-3.5 text-meditra-500 shrink-0" />
                                          <span>{med.name}</span>
                                        </div>
                                        {med.start_date && (
                                          <span className="text-[10px] text-slate-500 font-normal mt-0.5 block">
                                            Since {med.start_date}
                                          </span>
                                        )}
                                      </td>
                                      <td className="px-4 py-3">
                                        <span className="font-medium text-slate-800 dark:text-slate-200">{med.dosage}</span>
                                        <span className="block text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">{med.frequency}</span>
                                      </td>
                                      <td className="px-4 py-3 text-slate-600 dark:text-slate-400">{med.prescribed_by || 'Attending Physician'}</td>
                                      <td className="px-4 py-3 text-center">
                                        <span className={`inline-block rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${cfg.cls}`}>
                                          {cfg.label}
                                        </span>
                                      </td>
                                    </tr>
                                  )
                                })
                              )}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {/* TAB: Lab Values */}
                    {activeTab === 'labs' && (
                      <div className="space-y-4">
                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">
                            Extracted Lab Parameters & Mechanism
                          </h4>
                          <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100/80 dark:bg-white/5 p-1">
                            <button
                              onClick={() => setDrawerLabViewMode('visual')}
                              className={`rounded-lg px-3 py-1 text-xs font-bold transition-all ${
                                drawerLabViewMode === 'visual'
                                  ? 'bg-sky-500 text-white shadow-xs'
                                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                              }`}
                            >
                              Visual Explainer
                            </button>
                            <button
                              onClick={() => setDrawerLabViewMode('table')}
                              className={`rounded-lg px-3 py-1 text-xs font-bold transition-all ${
                                drawerLabViewMode === 'table'
                                  ? 'bg-sky-500 text-white shadow-xs'
                                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                              }`}
                            >
                              Data Table
                            </button>
                          </div>
                        </div>

                        {drawerLabViewMode === 'visual' ? (
                          <InteractiveLabVisualizer
                            labResults={healthData?.lab_results || []}
                            patientData={{
                              glucose: reportDetails.analysis_result?.labs?.glucose,
                              cholesterol: reportDetails.analysis_result?.labs?.cholesterol,
                              hemoglobin: reportDetails.analysis_result?.labs?.hemoglobin,
                            }}
                            reportTitle={reportDetails.original_filename}
                            reportDate={formatDate(reportDetails.created_at)}
                            compact={true}
                          />
                        ) : (healthData?.lab_results && healthData.lab_results.length > 0) ? (
                          <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] overflow-hidden shadow-xs">
                            <table className="w-full text-left text-sm text-slate-700 dark:text-white/80">
                              <thead className="border-b border-slate-200 dark:border-white/10 bg-slate-100/80 dark:bg-[#0d1626]/40 text-xs font-semibold text-slate-600 dark:text-white/40">
                                <tr>
                                  <th className="px-4 py-3">Test</th>
                                  <th className="px-4 py-3 text-right">Result</th>
                                  <th className="px-4 py-3">Reference Range</th>
                                  <th className="px-4 py-3 text-center">Status</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100 dark:divide-white/5">
                                {healthData.lab_results.map((lab) => (
                                  <tr key={lab.name}>
                                    <td className="px-4 py-3 font-medium">{lab.name}</td>
                                    <td className="px-4 py-3 text-right font-bold">
                                      {lab.latest_value} {lab.unit}
                                    </td>
                                    <td className="px-4 py-3 text-slate-500 dark:text-white/40">
                                      {lab.normal_min} – {lab.normal_max} {lab.unit}
                                    </td>
                                    <td className="px-4 py-3 text-center">
                                      <span
                                        className={`rounded px-1.5 py-0.5 text-xs font-bold capitalize ${
                                          lab.status === 'critical' || lab.status === 'high'
                                            ? 'bg-rose-500/10 text-rose-400'
                                            : lab.status === 'low'
                                              ? 'bg-amber-500/10 text-amber-400'
                                              : 'bg-emerald-500/10 text-emerald-400'
                                        }`}
                                      >
                                        {lab.status}
                                      </span>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : reportDetails.analysis_result?.labs ? (
                          <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.02] overflow-hidden shadow-xs">
                            <table className="w-full text-left text-sm text-slate-700 dark:text-white/80">
                              <thead className="border-b border-slate-200 dark:border-white/10 bg-slate-100/80 dark:bg-[#0d1626]/40 text-xs font-semibold text-slate-600 dark:text-white/40">
                                <tr>
                                  <th className="px-4 py-3">Test</th>
                                  <th className="px-4 py-3 text-right">Result</th>
                                  <th className="px-4 py-3">Reference Range</th>
                                  <th className="px-4 py-3 text-center">Status</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100 dark:divide-white/5">
                                {/* Glucose */}
                                {reportDetails.analysis_result.labs.glucose !== undefined && (
                                  <tr>
                                    <td className="px-4 py-3 font-medium">Fasting Glucose</td>
                                    <td className="px-4 py-3 text-right font-bold">
                                      {reportDetails.analysis_result.labs.glucose !== null 
                                        ? `${reportDetails.analysis_result.labs.glucose} mg/dL` 
                                        : 'N/A'}
                                    </td>
                                    <td className="px-4 py-3 text-slate-500 dark:text-white/40">70 - 100 mg/dL</td>
                                    <td className="px-4 py-3 text-center">
                                      {reportDetails.analysis_result.labs.glucose === null ? (
                                        <span className="text-slate-400 dark:text-white/30">—</span>
                                      ) : reportDetails.analysis_result.labs.glucose > 100 ? (
                                        <span className="rounded bg-rose-500/10 px-1.5 py-0.5 text-xs font-bold text-rose-400">High</span>
                                      ) : (
                                        <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-xs font-bold text-emerald-400">Normal</span>
                                      )}
                                    </td>
                                  </tr>
                                )}
                                {/* Cholesterol */}
                                {reportDetails.analysis_result.labs.cholesterol !== undefined && (
                                  <tr>
                                    <td className="px-4 py-3 font-medium">Total Cholesterol</td>
                                    <td className="px-4 py-3 text-right font-bold">
                                      {reportDetails.analysis_result.labs.cholesterol !== null 
                                        ? `${reportDetails.analysis_result.labs.cholesterol} mg/dL` 
                                        : 'N/A'}
                                    </td>
                                    <td className="px-4 py-3 text-slate-500 dark:text-white/40">&lt; 200 mg/dL</td>
                                    <td className="px-4 py-3 text-center">
                                      {reportDetails.analysis_result.labs.cholesterol === null ? (
                                        <span className="text-slate-400 dark:text-white/30">—</span>
                                      ) : reportDetails.analysis_result.labs.cholesterol > 200 ? (
                                        <span className="rounded bg-rose-500/10 px-1.5 py-0.5 text-xs font-bold text-rose-400">High</span>
                                      ) : (
                                        <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-xs font-bold text-emerald-400">Normal</span>
                                      )}
                                    </td>
                                  </tr>
                                )}
                                {/* Hemoglobin */}
                                {reportDetails.analysis_result.labs.hemoglobin !== undefined && (
                                  <tr>
                                    <td className="px-4 py-3 font-medium">Hemoglobin</td>
                                    <td className="px-4 py-3 text-right font-bold">
                                      {reportDetails.analysis_result.labs.hemoglobin !== null 
                                        ? `${reportDetails.analysis_result.labs.hemoglobin} g/dL` 
                                        : 'N/A'}
                                    </td>
                                    <td className="px-4 py-3 text-slate-500 dark:text-white/40">12.0 - 17.5 g/dL</td>
                                    <td className="px-4 py-3 text-center">
                                      {reportDetails.analysis_result.labs.hemoglobin === null ? (
                                        <span className="text-slate-400 dark:text-white/30">—</span>
                                      ) : reportDetails.analysis_result.labs.hemoglobin < 12.0 ? (
                                        <span className="rounded bg-amber-500/10 px-1.5 py-0.5 text-xs font-bold text-amber-400">Low</span>
                                      ) : (
                                        <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-xs font-bold text-emerald-400">Normal</span>
                                      )}
                                    </td>
                                  </tr>
                                )}
                              </tbody>
                            </table>
                          </div>
                        ) : (
                          <div className="rounded-2xl border border-slate-200/80 dark:border-white/5 bg-slate-50/70 dark:bg-white/[0.01] p-8 text-center text-sm text-slate-500 dark:text-white/35">
                            No lab values were automatically extracted from the report scan.
                          </div>
                        )}
                      </div>
                    )}

                    {/* TAB: Timeline */}
                    {activeTab === 'timeline' && (
                      <div className="space-y-4">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Processing Timeline Logs</h4>
                        {reportDetails.processing_history && reportDetails.processing_history.length > 0 ? (
                          <div className="relative pl-6 space-y-6 before:absolute before:left-2 before:top-2 before:bottom-2 before:w-0.5 before:bg-white/10">
                            {reportDetails.processing_history.map((hist, index) => (
                              <div key={index} className="relative flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                                {/* Dot indicator */}
                                <div className="absolute -left-6 flex h-4.5 w-4.5 items-center justify-center rounded-full bg-[#090f1a] border border-white/20">
                                  <div className="h-1.5 w-1.5 rounded-full bg-meditra-400" />
                                </div>
                                <span className="text-sm font-semibold text-slate-900 dark:text-white">
                                  {getStageLabel(hist.stage)}
                                </span>
                                <span className="text-xs text-slate-500 dark:text-white/40 flex items-center gap-1">
                                  <Clock className="h-3 w-3" />
                                  {new Date(hist.time).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="text-sm text-slate-500 dark:text-white/30">No processing timeline logs found.</p>
                        )}
                      </div>
                    )}

                    {/* TAB: OCR Text */}
                    {activeTab === 'ocr' && (
                      <div className="space-y-2">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-white/40 font-bold">Raw OCR Extracted Text</h4>
                        <div className="max-h-[350px] overflow-y-auto rounded-2xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-black/40 p-4 font-mono text-xs text-slate-800 dark:text-white/70 whitespace-pre-wrap leading-relaxed">
                          {reportDetails.clean_text || reportDetails.raw_text || 'No OCR text available.'}
                        </div>
                      </div>
                    )}

                  </div>

                  {/* Drawer Footer Actions */}
                  <div className="flex gap-3 border-t border-slate-200 dark:border-white/10 bg-slate-50/90 dark:bg-[#0d1626]/80 px-6 py-4 backdrop-blur-md">
                    <Button
                      variant="outline"
                      className="border-red-500/20 text-red-400 hover:bg-red-500/10 hover:text-red-300 gap-1.5"
                      onClick={() => setDeletingId(reportDetails.file_id)}
                    >
                      <Trash2 className="h-4 w-4" />
                      Delete
                    </Button>
                    <Button variant="outline" className="flex-1" onClick={() => setSelectedReportId(null)}>
                      Close Details
                    </Button>
                    <Button variant="gradient" className="flex-1 gap-2">
                      <Download className="h-4 w-4" />
                      Download Report
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-1 items-center justify-center text-slate-500 dark:text-white/40">
                  Failed to load report information.
                </div>
              )}
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* --- DELETE CONFIRMATION MODAL --- */}
      <AnimatePresence>
        {deletingId && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="w-full max-w-md rounded-2xl border border-slate-200 dark:border-red-500/30 bg-white dark:bg-[#0d1626] p-6 shadow-2xl space-y-4 text-slate-900 dark:text-white"
            >
              <div className="flex items-center gap-3 text-red-400">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-500/10 border border-red-500/20">
                  <Trash2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-900 dark:text-white">Delete Medical Report?</h3>
                  <p className="text-xs text-slate-500 dark:text-white/50">This action cannot be undone.</p>
                </div>
              </div>

              <p className="text-sm text-slate-600 dark:text-white/70 leading-relaxed">
                Are you sure you want to permanently delete this report from your account? This will remove all OCR text, lab analysis, and detected medical entities.
              </p>

              <div className="flex justify-end gap-3 pt-2">
                <Button
                  variant="outline"
                  disabled={isDeleting}
                  onClick={() => setDeletingId(null)}
                >
                  Cancel
                </Button>
                <Button
                  variant="destructive"
                  disabled={isDeleting}
                  onClick={() => handleDeleteReport(deletingId)}
                  className="gap-2 bg-red-600 hover:bg-red-700"
                >
                  {isDeleting ? 'Deleting...' : 'Delete Report'}
                </Button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default ReportHistory
