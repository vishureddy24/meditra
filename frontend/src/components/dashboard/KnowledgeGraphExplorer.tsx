import React, { useState, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Share2, Shield, Pill, AlertTriangle, BookOpen, User,
  ExternalLink, Search, RefreshCw, Info, ChevronRight, X,
  Layers, Zap, CheckCircle2,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import type { GraphNodeItem, GraphEdgeItem, KnowledgeGraphData, GraphNodeCategory } from '@/types/health'

interface KnowledgeGraphExplorerProps {
  data: KnowledgeGraphData
  onRefresh?: () => void
  isLoading?: boolean
}

const categoryConfig: Record<
  GraphNodeCategory,
  { label: string; color: string; border: string; bg: string; text: string; icon: React.ReactNode }
> = {
  patient: {
    label: 'Patient',
    color: '#2563EB',
    border: 'border-blue-500/40',
    bg: 'bg-blue-500/10 dark:bg-blue-500/20',
    text: 'text-blue-700 dark:text-blue-300',
    icon: <User className="h-4 w-4" />,
  },
  condition: {
    label: 'Condition / Disease',
    color: '#D97706',
    border: 'border-amber-500/40',
    bg: 'bg-amber-500/10 dark:bg-amber-500/20',
    text: 'text-amber-700 dark:text-amber-300',
    icon: <Shield className="h-4 w-4" />,
  },
  medication: {
    label: 'Medication Exposure',
    color: '#059669',
    border: 'border-emerald-500/40',
    bg: 'bg-emerald-500/10 dark:bg-emerald-500/20',
    text: 'text-emerald-700 dark:text-emerald-300',
    icon: <Pill className="h-4 w-4" />,
  },
  interaction: {
    label: 'Interaction / Safety Risk',
    color: '#7C3AED',
    border: 'border-purple-500/40',
    bg: 'bg-purple-500/10 dark:bg-purple-500/20',
    text: 'text-purple-700 dark:text-purple-300',
    icon: <AlertTriangle className="h-4 w-4" />,
  },
  evidence: {
    label: 'Evidence & Monograph',
    color: '#0891B2',
    border: 'border-cyan-500/40',
    bg: 'bg-cyan-500/10 dark:bg-cyan-500/20',
    text: 'text-cyan-700 dark:text-cyan-300',
    icon: <BookOpen className="h-4 w-4" />,
  },
}

export const KnowledgeGraphExplorer: React.FC<KnowledgeGraphExplorerProps> = ({
  data,
  onRefresh,
  isLoading = false,
}) => {
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [activeCategory, setActiveCategory] = useState<string>('all')
  const [searchQuery, setSearchQuery] = useState<string>('')

  // 1. Calculate positions in a radial concentric layout
  const { nodePositions, centerNodeId } = useMemo(() => {
    const center = data.nodes.find((n) => n.category === 'patient') ?? data.nodes[0]
    const centerId = center ? center.id : 'pat'
    const positions: Record<string, { x: number; y: number; r: number }> = {}

    // Center coordinates
    const cx = 400
    const cy = 250
    positions[centerId] = { x: cx, y: cy, r: 32 }

    // Ring 1: Conditions and Medications (inner orbit radius = 135)
    const ring1 = data.nodes.filter(
      (n) => n.id !== centerId && (n.category === 'condition' || n.category === 'medication')
    )
    const ring1Radius = 135
    ring1.forEach((node, idx) => {
      const angle = (idx / Math.max(1, ring1.length)) * 2 * Math.PI - Math.PI / 2
      positions[node.id] = {
        x: cx + Math.cos(angle) * ring1Radius,
        y: cy + Math.sin(angle) * (ring1Radius * 0.85),
        r: 22,
      }
    })

    // Ring 2: Interactions and Evidence (outer orbit radius = 225)
    const ring2 = data.nodes.filter(
      (n) => n.id !== centerId && n.category !== 'condition' && n.category !== 'medication'
    )
    const ring2Radius = 225
    ring2.forEach((node, idx) => {
      const angle = ((idx + 0.5) / Math.max(1, ring2.length)) * 2 * Math.PI - Math.PI / 2
      positions[node.id] = {
        x: cx + Math.cos(angle) * ring2Radius,
        y: cy + Math.sin(angle) * (ring2Radius * 0.88),
        r: 20,
      }
    })

    return { nodePositions: positions, centerNodeId: centerId }
  }, [data])

  // Filter nodes based on category and search
  const visibleNodeIds = useMemo(() => {
    const set = new Set<string>()
    data.nodes.forEach((n) => {
      const catMatch = activeCategory === 'all' || n.category === activeCategory
      const searchMatch = !searchQuery || n.name.toLowerCase().includes(searchQuery.toLowerCase())
      if (catMatch && searchMatch) {
        set.add(n.id)
      }
    })
    // Center node is always visible
    if (centerNodeId) set.add(centerNodeId)
    return set
  }, [data, activeCategory, searchQuery, centerNodeId])

  // Selected node details
  const selectedNode = useMemo(
    () => data.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [data, selectedNodeId]
  )

  // Find incoming and outgoing edges for selected node
  const nodeConnections = useMemo(() => {
    if (!selectedNodeId) return { incoming: [], outgoing: [] }
    const out = data.edges.filter((e) => e.source === selectedNodeId)
    const inc = data.edges.filter((e) => e.target === selectedNodeId)
    return { incoming: inc, outgoing: out }
  }, [data, selectedNodeId])

  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-[#0B1120] shadow-sm transition-colors">
      {/* Top Header & Controls */}
      <div className="flex flex-col gap-4 border-b border-slate-200/80 dark:border-slate-800/80 p-4 sm:flex-row sm:items-center sm:justify-between bg-slate-50/50 dark:bg-slate-900/50 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-meditra-500/10 text-meditra-600 dark:text-meditra-400">
            <Share2 className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Clinical Knowledge Graph Explorer
              </h3>
              <Badge variant="outline" className="text-[10px] uppercase font-bold tracking-wider text-meditra-700 dark:text-meditra-300">
                2-Hop Provenance
              </Badge>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
              Explore multi-hop relationships: <span className="font-semibold text-slate-700 dark:text-slate-300">:Patient</span> → <span className="font-semibold text-slate-700 dark:text-slate-300">:Medication</span> → <span className="font-semibold text-slate-700 dark:text-slate-300">:Interaction</span> → <span className="font-semibold text-slate-700 dark:text-slate-300">:Evidence</span>
            </p>
          </div>
        </div>

        {/* Filter Pills & Refresh */}
        <div className="flex flex-wrap items-center gap-2">
          {onRefresh && (
            <Button
              variant="outline"
              size="sm"
              onClick={onRefresh}
              disabled={isLoading}
              className="h-8 gap-1.5 text-xs border-slate-200 dark:border-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
              Refresh Graph
            </Button>
          )}
        </div>
      </div>

      {/* Sub-toolbar: Search & Category Filter */}
      <div className="flex flex-col gap-2 border-b border-slate-200/60 dark:border-slate-800/60 px-4 py-2.5 sm:flex-row sm:items-center sm:justify-between bg-white dark:bg-slate-900/30">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setActiveCategory('all')}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
              activeCategory === 'all'
                ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
            }`}
          >
            All Elements ({data.nodes.length})
          </button>
          {(['condition', 'medication', 'interaction', 'evidence'] as GraphNodeCategory[]).map((cat) => {
            const count = data.nodes.filter((n) => n.category === cat).length
            const cfg = categoryConfig[cat]
            return (
              <button
                key={cat}
                onClick={() => setActiveCategory(cat)}
                className={`flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                  activeCategory === cat
                    ? `${cfg.bg} ${cfg.text} ring-1 ring-inset ${cfg.border}`
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                }`}
              >
                <span>{cfg.label.split(' ')[0]}</span>
                <span className="opacity-70 text-[10px]">({count})</span>
              </button>
            )
          })}
        </div>

        {/* Search Input */}
        <div className="relative w-full sm:w-56">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search nodes..."
            className="h-8 w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 pl-8 pr-3 text-xs text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-meditra-500 focus:outline-none focus:ring-1 focus:ring-meditra-500"
          />
        </div>
      </div>

      {/* Main Graph Canvas Area */}
      <div className="relative flex flex-col lg:flex-row min-h-[480px]">
        {/* SVG Visualization Canvas */}
        <div className="relative flex-1 overflow-x-auto bg-slate-50/40 dark:bg-slate-950/40">
          <svg
            viewBox="0 0 800 500"
            className="w-full h-[480px] min-w-[700px] select-none"
          >
            <defs>
              {/* Concentric guide circles */}
              <pattern id="graph-grid" width="20" height="20" patternUnits="userSpaceOnUse">
                <circle cx="1" cy="1" r="1" className="fill-slate-200 dark:fill-slate-800" />
              </pattern>
              {/* Arrow markers for relationships */}
              <marker id="arrow" viewBox="0 0 10 10" refX="24" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 9 5 L 0 9 z" className="fill-slate-400 dark:fill-slate-600" />
              </marker>
              <marker id="arrow-active" viewBox="0 0 10 10" refX="24" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 9 5 L 0 9 z" className="fill-meditra-500" />
              </marker>
            </defs>

            {/* Subtle background grid */}
            <rect width="800" height="500" fill="url(#graph-grid)" opacity="0.6" />

            {/* Orbit guidelines */}
            <circle cx="400" cy="250" r="135" fill="none" stroke="currentColor" className="text-slate-200 dark:text-slate-800/80" strokeDasharray="4 4" />
            <circle cx="400" cy="250" r="225" fill="none" stroke="currentColor" className="text-slate-200 dark:text-slate-800/50" strokeDasharray="3 3" />

            {/* 1. Edges / Relationship Lines */}
            {data.edges.map((edge) => {
              const srcPos = nodePositions[edge.source]
              const tgtPos = nodePositions[edge.target]
              if (!srcPos || !tgtPos) return null

              const isVisible = visibleNodeIds.has(edge.source) && visibleNodeIds.has(edge.target)
              if (!isVisible) return null

              const isEdgeActive =
                selectedNodeId === edge.source || selectedNodeId === edge.target
              const strokeColor = isEdgeActive
                ? '#2563EB'
                : edge.severity === 'high' || edge.label === 'CONTRAINDICATED_IN'
                  ? '#EF4444'
                  : edge.severity === 'moderate'
                    ? '#F59E0B'
                    : '#94A3B8'

              // Calculate edge midpoint for relationship label
              const midX = (srcPos.x + tgtPos.x) / 2
              const midY = (srcPos.y + tgtPos.y) / 2

              return (
                <g key={edge.id} className="transition-all duration-300">
                  <line
                    x1={srcPos.x}
                    y1={srcPos.y}
                    x2={tgtPos.x}
                    y2={tgtPos.y}
                    stroke={strokeColor}
                    strokeWidth={isEdgeActive ? 2.5 : 1.25}
                    strokeDasharray={edge.label === 'SUPPORTED_BY' ? '4 3' : undefined}
                    opacity={isEdgeActive ? 0.95 : 0.45}
                    markerEnd={isEdgeActive ? 'url(#arrow-active)' : 'url(#arrow)'}
                  />
                  {isEdgeActive && (
                    <g transform={`translate(${midX}, ${midY})`}>
                      <rect
                        x="-48"
                        y="-10"
                        width="96"
                        height="18"
                        rx="4"
                        className="fill-white dark:fill-slate-900 stroke-slate-200 dark:stroke-slate-700"
                        strokeWidth="1"
                      />
                      <text
                        textAnchor="middle"
                        y="3"
                        className="text-[9px] font-bold fill-slate-700 dark:fill-slate-300 select-none uppercase tracking-wider"
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              )
            })}

            {/* 2. Nodes */}
            {data.nodes.map((node) => {
              const pos = nodePositions[node.id]
              if (!pos) return null

              const isVisible = visibleNodeIds.has(node.id)
              if (!isVisible) return null

              const isSelected = selectedNodeId === node.id
              const cfg = categoryConfig[node.category]

              return (
                <g
                  key={node.id}
                  transform={`translate(${pos.x}, ${pos.y})`}
                  onClick={() => setSelectedNodeId(node.id)}
                  className="cursor-pointer group transition-transform duration-200"
                >
                  {/* Selection pulse halo */}
                  {isSelected && (
                    <circle
                      r={pos.r + 9}
                      fill="none"
                      stroke={cfg.color}
                      strokeWidth="2"
                      opacity="0.6"
                      strokeDasharray="4 4"
                      className="animate-spin"
                      style={{ animationDuration: '10s' }}
                    />
                  )}

                  {/* Node circle background */}
                  <circle
                    r={pos.r}
                    fill={node.category === 'patient' ? '#2563EB' : 'white'}
                    stroke={isSelected ? cfg.color : '#CBD5E1'}
                    strokeWidth={isSelected ? 3 : 1.5}
                    className="dark:fill-slate-900 dark:stroke-slate-700 shadow-sm transition-all group-hover:scale-110"
                  />

                  {/* Icon or Initials in circle */}
                  <circle
                    r={pos.r - 4}
                    fill={cfg.color}
                    opacity={node.category === 'patient' ? 0.95 : 0.15}
                  />

                  {/* Text Label Below Node */}
                  <text
                    y={pos.r + 14}
                    textAnchor="middle"
                    className={`text-[11px] font-bold select-none transition-colors ${
                      isSelected
                        ? 'fill-slate-900 dark:fill-white font-extrabold'
                        : 'fill-slate-700 dark:fill-slate-300 group-hover:fill-slate-900 dark:group-hover:fill-white'
                    }`}
                  >
                    {node.name.length > 20 ? `${node.name.slice(0, 18)}...` : node.name}
                  </text>

                  {/* Small category tag */}
                  <text
                    y={pos.r + 26}
                    textAnchor="middle"
                    className="text-[9px] fill-slate-400 dark:fill-slate-500 uppercase tracking-widest font-semibold select-none"
                  >
                    {node.label}
                  </text>
                </g>
              )
            })}
          </svg>

          {/* Quick Helper Floating Badge */}
          <div className="absolute bottom-3 left-3 flex items-center gap-2 rounded-xl border border-slate-200/90 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 px-3 py-1.5 text-[11px] text-slate-600 dark:text-slate-400 backdrop-blur-md shadow-xs">
            <Info className="h-3.5 w-3.5 text-meditra-600 dark:text-meditra-400" />
            <span>Click any node to view verified clinical provenance and evidence links.</span>
          </div>
        </div>

        {/* Right Side Provenance Inspector Drawer */}
        <AnimatePresence>
          {selectedNode ? (
            <motion.div
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              className="w-full lg:w-80 border-t lg:border-t-0 lg:border-l border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-col justify-between"
            >
              <div className="space-y-4">
                {/* Node Category & Close */}
                <div className="flex items-center justify-between">
                  <Badge
                    variant="outline"
                    className={`gap-1.5 text-xs font-semibold ${categoryConfig[selectedNode.category].bg} ${categoryConfig[selectedNode.category].text} ${categoryConfig[selectedNode.category].border}`}
                  >
                    {categoryConfig[selectedNode.category].icon}
                    {categoryConfig[selectedNode.category].label}
                  </Badge>
                  <button
                    onClick={() => setSelectedNodeId(null)}
                    className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-white"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {/* Node Title */}
                <div>
                  <h4 className="text-lg font-bold text-slate-900 dark:text-white leading-snug">
                    {selectedNode.name}
                  </h4>
                  {selectedNode.severity && (
                    <div className="mt-1 flex items-center gap-2">
                      <span className="text-xs text-slate-500">Risk Severity:</span>
                      <span
                        className={`rounded px-1.5 py-0.2 text-[11px] font-bold uppercase tracking-wider ${
                          selectedNode.severity === 'high'
                            ? 'bg-rose-500/10 text-rose-700 dark:text-rose-300'
                            : selectedNode.severity === 'moderate'
                              ? 'bg-amber-500/10 text-amber-700 dark:text-amber-300'
                              : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                        }`}
                      >
                        {selectedNode.severity}
                      </span>
                    </div>
                  )}
                </div>

                {/* Node Details Attributes */}
                <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-3.5 space-y-2 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 text-[10px]">
                    Clinical Metadata & Provenance
                  </p>
                  {Object.entries(selectedNode.details).map(([key, val]) => {
                    if (val === null || val === undefined) return null
                    if (key === 'url') return null
                    return (
                      <div key={key} className="flex justify-between items-start gap-2 pt-1 border-t border-slate-200/40 dark:border-slate-700/40 first:border-0 first:pt-0">
                        <span className="capitalize text-slate-500 dark:text-slate-400 shrink-0">
                          {key.replace('_', ' ')}:
                        </span>
                        <span className="font-medium text-slate-900 dark:text-white text-right break-words">
                          {String(val)}
                        </span>
                      </div>
                    )
                  })}
                </div>

                {/* External Verified Link if Evidence Source */}
                {selectedNode.details.url && (
                  <a
                    href={selectedNode.details.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center justify-between rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-3 text-xs font-semibold text-cyan-700 dark:text-cyan-300 hover:bg-cyan-500/15 transition-colors"
                  >
                    <span className="flex items-center gap-1.5">
                      <BookOpen className="h-4 w-4" />
                      View PubMed / NIH Monograph
                    </span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}

                {/* Graph Neighborhood Connectivity */}
                <div className="space-y-2 pt-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Connected Relationships
                  </p>
                  <div className="space-y-1.5 max-h-36 overflow-y-auto pr-1">
                    {nodeConnections.outgoing.map((e) => {
                      const tgt = data.nodes.find((n) => n.id === e.target)
                      return (
                        <div
                          key={e.id}
                          onClick={() => setSelectedNodeId(e.target)}
                          className="flex items-center justify-between rounded-lg p-2 text-xs bg-slate-100/70 dark:bg-slate-800/50 hover:bg-slate-200/70 dark:hover:bg-slate-700/60 cursor-pointer transition-colors"
                        >
                          <span className="font-semibold text-meditra-600 dark:text-meditra-400 text-[10px] uppercase">
                            {e.label} →
                          </span>
                          <span className="truncate font-medium text-slate-800 dark:text-slate-200 max-w-[140px]">
                            {tgt?.name ?? e.target}
                          </span>
                        </div>
                      )
                    })}
                    {nodeConnections.incoming.map((e) => {
                      const src = data.nodes.find((n) => n.id === e.source)
                      return (
                        <div
                          key={e.id}
                          onClick={() => setSelectedNodeId(e.source)}
                          className="flex items-center justify-between rounded-lg p-2 text-xs bg-slate-100/70 dark:bg-slate-800/50 hover:bg-slate-200/70 dark:hover:bg-slate-700/60 cursor-pointer transition-colors"
                        >
                          <span className="font-semibold text-slate-500 dark:text-slate-400 text-[10px] uppercase">
                            ← {e.label}
                          </span>
                          <span className="truncate font-medium text-slate-800 dark:text-slate-200 max-w-[140px]">
                            {src?.name ?? e.source}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                </div>
              </div>

              {/* Bottom Node Context Footer */}
              <div className="pt-4 border-t border-slate-200/60 dark:border-slate-800/60 text-[11px] text-slate-500 flex items-center justify-between">
                <span>Node ID: {selectedNode.id}</span>
                <span className="text-emerald-600 dark:text-emerald-400 font-semibold flex items-center gap-1">
                  <CheckCircle2 className="h-3 w-3" /> MediTra Verified
                </span>
              </div>
            </motion.div>
          ) : (
            <div className="hidden lg:flex w-80 border-l border-slate-200 dark:border-slate-800 bg-slate-50/40 dark:bg-slate-900/20 p-6 flex-col items-center justify-center text-center text-slate-400 space-y-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-200/60 dark:bg-slate-800 text-slate-400">
                <Layers className="h-6 w-6" />
              </div>
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                No Node Selected
              </p>
              <p className="text-[11px] text-slate-500 max-w-[200px]">
                Click any circle in the graph to inspect clinical assertions, ICD codes, and citations.
              </p>
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
