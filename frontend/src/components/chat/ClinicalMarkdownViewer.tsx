import React from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  AlertTriangle,
  Info,
  AlertOctagon,
  CheckCircle2,
  ExternalLink,
  ShieldAlert,
  Sparkles,
  Layers,
  Activity,
  FileCheck2,
  Stethoscope,
  BookOpen,
} from 'lucide-react'

interface ClinicalMarkdownViewerProps {
  content: string
}

export const ClinicalMarkdownViewer: React.FC<ClinicalMarkdownViewerProps> = ({ content }) => {
  return (
    <div className="clinical-markdown text-sm leading-relaxed text-slate-100">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children, ...props }) => (
            <h1 className="mt-4 mb-2 text-lg font-bold text-white border-b border-white/10 pb-1" {...props}>
              {children}
            </h1>
          ),
          h2: ({ children, ...props }) => (
            <h2 className="mt-4 mb-2 text-base font-bold text-emerald-300" {...props}>
              {children}
            </h2>
          ),
          h3: ({ children, ...props }) => {
            const headingText = String(children || '')
            let icon = <Activity className="h-4 w-4 text-emerald-400" />
            if (headingText.includes('1.') || headingText.toLowerCase().includes('verdict')) {
              icon = <Stethoscope className="h-4 w-4 text-emerald-400" />
            } else if (headingText.includes('2.') || headingText.toLowerCase().includes('exposure')) {
              icon = <Layers className="h-4 w-4 text-teal-400" />
            } else if (headingText.includes('3.') || headingText.toLowerCase().includes('matrix')) {
              icon = <Activity className="h-4 w-4 text-cyan-400" />
            } else if (headingText.includes('4.') || headingText.toLowerCase().includes('mechanism')) {
              icon = <Sparkles className="h-4 w-4 text-amber-400" />
            } else if (headingText.includes('5.') || headingText.toLowerCase().includes('literature')) {
              icon = <BookOpen className="h-4 w-4 text-indigo-400" />
            } else if (headingText.includes('6.') || headingText.toLowerCase().includes('semantics')) {
              icon = <FileCheck2 className="h-4 w-4 text-sky-400" />
            } else if (headingText.includes('7.') || headingText.toLowerCase().includes('guidance')) {
              icon = <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            }

            return (
              <h3 className="mt-4 mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-white/90 border-b border-white/10 pb-1.5" {...props}>
                <span className="flex h-5 w-5 items-center justify-center rounded bg-white/5 border border-white/10">
                  {icon}
                </span>
                <span>{children}</span>
              </h3>
            )
          },
          p: ({ children, ...props }) => (
            <p className="my-2 leading-relaxed text-slate-200" {...props}>
              {children}
            </p>
          ),
          ul: ({ children, ...props }) => (
            <ul className="my-2 space-y-1.5 pl-5 list-disc marker:text-emerald-500/70" {...props}>
              {children}
            </ul>
          ),
          ol: ({ children, ...props }) => (
            <ol className="my-2 space-y-1.5 pl-5 list-decimal marker:text-emerald-500/70" {...props}>
              {children}
            </ol>
          ),
          li: ({ children, ...props }) => (
            <li className="leading-relaxed text-slate-200 text-xs sm:text-sm" {...props}>
              {children}
            </li>
          ),
          table: ({ children, ...props }) => (
            <div className="my-3 overflow-x-auto rounded-xl border border-white/10 bg-slate-950/60 shadow-md">
              <table className="w-full border-collapse text-left text-xs" {...props}>
                {children}
              </table>
            </div>
          ),
          thead: ({ children, ...props }) => (
            <thead className="border-b border-white/15 bg-slate-900/90 text-white/90" {...props}>
              {children}
            </thead>
          ),
          th: ({ children, ...props }) => (
            <th className="px-3 py-2.5 font-bold uppercase tracking-wider text-[11px] text-white/70" {...props}>
              {children}
            </th>
          ),
          tbody: ({ children, ...props }) => (
            <tbody className="divide-y divide-white/5" {...props}>
              {children}
            </tbody>
          ),
          tr: ({ children, ...props }) => (
            <tr className="border-b border-white/5 transition-colors hover:bg-white/[0.02]" {...props}>
              {children}
            </tr>
          ),
          td: ({ children, ...props }) => (
            <td className="px-3 py-2 text-slate-200" {...props}>
              {children}
            </td>
          ),
          blockquote: ({ children }) => {
            const extractText = (node: any): string => {
              if (!node) return ''
              if (typeof node === 'string') return node
              if (Array.isArray(node)) return node.map(extractText).join('')
              if (node.props && node.props.children) return extractText(node.props.children)
              return ''
            }
            const text = extractText(children).trim()

            if (text.startsWith('[!NOTE]')) {
              const cleanText = text.replace(/^\[!NOTE\]\s*/, '')
              return (
                <div className="my-3 flex items-start gap-3 rounded-xl border border-sky-500/30 bg-sky-950/25 p-3.5 text-xs text-sky-200">
                  <Info className="h-4 w-4 shrink-0 text-sky-400 mt-0.5" />
                  <div className="leading-relaxed whitespace-pre-wrap">{cleanText}</div>
                </div>
              )
            }
            if (text.startsWith('[!WARNING]')) {
              const cleanText = text.replace(/^\[!WARNING\]\s*/, '')
              return (
                <div className="my-3 flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-950/25 p-3.5 text-xs text-amber-200">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
                  <div className="leading-relaxed whitespace-pre-wrap">{cleanText}</div>
                </div>
              )
            }
            if (text.startsWith('[!CAUTION]')) {
              const cleanText = text.replace(/^\[!CAUTION\]\s*/, '')
              return (
                <div className="my-3 flex items-start gap-3 rounded-xl border border-rose-500/40 bg-rose-950/25 p-3.5 text-xs text-rose-200">
                  <AlertOctagon className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
                  <div className="leading-relaxed whitespace-pre-wrap">{cleanText}</div>
                </div>
              )
            }
            if (text.startsWith('[!IMPORTANT]')) {
              const cleanText = text.replace(/^\[!IMPORTANT\]\s*/, '')
              return (
                <div className="my-3 flex items-start gap-3 rounded-xl border border-indigo-500/40 bg-indigo-950/25 p-3.5 text-xs text-indigo-200">
                  <ShieldAlert className="h-4 w-4 shrink-0 text-indigo-400 mt-0.5" />
                  <div className="leading-relaxed whitespace-pre-wrap">{cleanText}</div>
                </div>
              )
            }
            if (text.startsWith('[!TIP]')) {
              const cleanText = text.replace(/^\[!TIP\]\s*/, '')
              return (
                <div className="my-3 flex items-start gap-3 rounded-xl border border-emerald-500/40 bg-emerald-950/25 p-3.5 text-xs text-emerald-200">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
                  <div className="leading-relaxed whitespace-pre-wrap">{cleanText}</div>
                </div>
              )
            }

            return (
              <blockquote className="my-2 border-l-2 border-emerald-500/40 pl-3 italic text-white/70">
                {children}
              </blockquote>
            )
          },
          a: ({ href, children, ...props }) => {
            const isExternal = href?.startsWith('http')
            return (
              <a
                href={href}
                target={isExternal ? '_blank' : undefined}
                rel={isExternal ? 'noopener noreferrer' : undefined}
                className="inline-flex items-center gap-0.5 font-medium text-emerald-400 underline underline-offset-2 hover:text-emerald-300 transition-colors"
                {...props}
              >
                {children}
                {isExternal && <ExternalLink className="inline h-3 w-3 ml-0.5 opacity-70" />}
              </a>
            )
          },
          code: ({ className, children, ...props }: any) => {
            const match = /language-(\w+)/.exec(className || '')
            const isInline = !match && !String(children).includes('\n')
            if (isInline) {
              return (
                <code
                  className="rounded bg-slate-800/90 px-1.5 py-0.5 font-mono text-[11px] text-emerald-300 border border-white/10"
                  {...props}
                >
                  {children}
                </code>
              )
            }
            return (
              <pre className="my-2 overflow-x-auto rounded-xl bg-slate-950/80 p-3 font-mono text-xs text-slate-200 border border-white/10">
                <code className={className} {...props}>
                  {children}
                </code>
              </pre>
            )
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}
