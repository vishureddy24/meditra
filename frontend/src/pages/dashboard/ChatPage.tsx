import { useEffect, useState, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Bot, 
  User, 
  Send, 
  Plus, 
  Trash2, 
  FileText, 
  BookOpen, 
  ShieldAlert, 
  ShieldCheck, 
  Sparkles, 
  Loader2,
  Pill,
  Activity,
  AlertTriangle,
  Copy,
  Check,
  X
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useToast } from '@/hooks/useToast'
import ConfirmationModal from '@/components/common/ConfirmationModal'
import ClinicalMechanismExplainer from '@/components/explainer/ClinicalMechanismExplainer'
import { BrandLogo } from '@/components/common/BrandLogo'
import { 
  sendChatMessage, 
  fetchChatHistory, 
  deleteChatConversation, 
  ChatMessage, 
  ChatThread 
} from '@/services/chatService'
import {
  EvidenceCard,
  SafetyOverviewBar,
  NotFoundDisclosureBanner,
  ClinicalMarkdownViewer
} from '@/components/chat'

const CLINICAL_QUICK_PROMPTS = [
  {
    title: 'Aspirin + Warfarin Interaction',
    prompt: 'Can I take Aspirin with my Warfarin?',
    icon: <Pill className="h-3.5 w-3.5 text-rose-400" />,
    badge: 'Major Bleeding Risk'
  },
  {
    title: 'Grapefruit + Atorvastatin',
    prompt: 'Is it safe to drink Grapefruit juice while taking Atorvastatin?',
    icon: <Activity className="h-3.5 w-3.5 text-amber-400" />,
    badge: 'CYP3A4 Food Interaction'
  },
  {
    title: 'Asthma + Aspirin Safety',
    prompt: 'Can an asthmatic patient take Aspirin?',
    icon: <ShieldAlert className="h-3.5 w-3.5 text-cyan-400" />,
    badge: '4-Tier AERD Evaluation'
  },
  {
    title: 'Vitamin C + Paracetamol',
    prompt: 'Can I safely take Vitamin C together with Paracetamol?',
    icon: <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />,
    badge: 'Safe Combination'
  }
]

export default function ChatPage() {
  const { toast } = useToast()
  
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      content: 'Hello! I am your **MediTra AI Clinical Assistant**. I analyze your longitudinal medication reconciliation history, clinical laboratory findings, and primary medical literature (DrugBank 6.0, PubMed, PMC BioC) to evaluate drug-drug, drug-food, and drug-disease safety.\n\n*Select a clinical scenario below or ask a question about your prescriptions.*',
    }
  ])
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [threads, setThreads] = useState<ChatThread[]>([])
  const [inputMessage, setInputMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(false)
  
  // Modals & UI feedback
  const [showExplainer, setShowExplainer] = useState(false)
  const [threadToDelete, setThreadToDelete] = useState<string | null>(null)
  const [deletingThread, setDeletingThread] = useState(false)
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null)
  const copyTimerRef = useRef<number | null>(null)

  const handleCopyResponse = async (content: string, idx: number) => {
    if (!content) return
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(content)
      } else {
        const textarea = document.createElement('textarea')
        textarea.value = content
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.focus()
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
      }
      setCopiedIdx(idx)
      if (copyTimerRef.current) {
        window.clearTimeout(copyTimerRef.current)
      }
      copyTimerRef.current = window.setTimeout(() => {
        setCopiedIdx(null)
      }, 2000)
      toast({ title: 'Response copied to clipboard' })
    } catch {
      toast({
        variant: 'destructive',
        title: 'Copy failed',
        description: 'Could not copy response to clipboard.',
      })
    }
  }
  
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, loading])

  const loadHistory = async () => {
    try {
      setHistoryLoading(true)
      const data = await fetchChatHistory()
      setThreads(data)
    } catch (err) {
      console.warn('Failed to fetch chat history:', err)
    } finally {
      setHistoryLoading(false)
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  const executeSend = async (messageText: string) => {
    const trimmed = messageText.trim()
    if (!trimmed || loading) return

    const userMsg: ChatMessage = {
      role: 'user',
      content: trimmed,
      created_at: new Date().toISOString()
    }

    setMessages((prev) => [...prev, userMsg])
    setInputMessage('')
    setLoading(true)

    try {
      const data = await sendChatMessage(trimmed, conversationId || undefined)
      
      if (data.conversation_id) {
        setConversationId(data.conversation_id)
      }

      const assistantMsg: ChatMessage = {
        role: 'assistant',
        content: data.response || data.answer || '',
        sources: data.sources,
        evidence_cards: data.evidence_cards,
        citations: data.citations,
        safety_metadata: data.safety_metadata,
        created_at: new Date().toISOString()
      }

      setMessages((prev) => [...prev, assistantMsg])
      loadHistory()
    } catch (err: any) {
      toast({
        variant: 'destructive',
        title: 'Clinical Engine Error',
        description: err.message || 'Unable to retrieve clinical analysis. Please try again.'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleSendMessage = (e: React.FormEvent) => {
    e.preventDefault()
    executeSend(inputMessage)
  }

  const handleNewChat = () => {
    setConversationId(null)
    setMessages([
      {
        role: 'assistant',
        content: 'Started new clinical consultation. How can I assist with your medications, laboratory reports, or drug interaction questions?',
      }
    ])
  }

  const handleSelectThread = (thread: ChatThread) => {
    setConversationId(thread.conversation_id)
    if (thread.messages && thread.messages.length > 0) {
      setMessages(thread.messages)
    } else {
      setMessages([
        {
          role: 'user',
          content: thread.title || 'Previous consultation'
        },
        {
          role: 'assistant',
          content: 'Consultation loaded. You may continue this clinical inquiry below.'
        }
      ])
    }
  }

  const confirmDeleteThread = async () => {
    if (!threadToDelete) return
    try {
      setDeletingThread(true)
      await deleteChatConversation(threadToDelete)
      if (conversationId === threadToDelete) {
        handleNewChat()
      }
      loadHistory()
      toast({ title: 'Consultation history deleted' })
      setThreadToDelete(null)
    } catch (err) {
      toast({ title: 'Failed to delete conversation', variant: 'destructive' })
    } finally {
      setDeletingThread(false)
    }
  }

  const isInitialState = messages.length <= 1

  return (
    <div className="flex h-[calc(100vh-6rem)] w-full gap-4 overflow-hidden p-2 text-foreground">
      {/* Sidebar History Drawer */}
      <div className="hidden w-72 flex-col rounded-2xl border border-border bg-card p-4 md:flex shadow-sm">
        <Button 
          onClick={handleNewChat}
          className="w-full justify-start gap-2 bg-primary text-primary-foreground font-semibold shadow-xs"
        >
          <Plus className="h-4 w-4" /> New Consultation
        </Button>

        <div className="mt-4 text-xs font-semibold text-muted-foreground uppercase tracking-wider px-1">
          Recent Consultations
        </div>

        <div className="mt-2 flex-1 overflow-y-auto space-y-1 pr-1">
          {historyLoading ? (
            <div className="flex justify-center p-4">
              <Loader2 className="h-5 w-5 animate-spin text-primary" />
            </div>
          ) : threads.length === 0 ? (
            <div className="text-xs text-muted-foreground italic p-2">No prior consultations recorded</div>
          ) : (
            threads.map((t) => {
              const active = t.conversation_id === conversationId
              return (
                <div
                  key={t.conversation_id}
                  onClick={() => handleSelectThread(t)}
                  className={`group flex items-center justify-between rounded-xl px-3 py-2.5 text-xs cursor-pointer transition-colors ${
                    active
                      ? 'bg-primary/10 text-primary font-semibold border border-primary/20'
                      : 'hover:bg-muted text-muted-foreground hover:text-foreground'
                  }`}
                >
                  <div className="flex items-center gap-2 truncate">
                    <FileText className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                    <span className="truncate">{t.title || 'Clinical Inquiry'}</span>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      setThreadToDelete(t.conversation_id)
                    }}
                    className="opacity-0 group-hover:opacity-100 p-1 hover:text-destructive transition-all"
                    aria-label="Delete consultation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              )
            })
          )}
        </div>
      </div>

      {/* Main Chat Interface */}
      <div className="flex flex-1 flex-col rounded-2xl border border-border bg-card shadow-md overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border px-6 py-4 bg-muted/20">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-card border border-border p-1 shadow-xs">
              <BrandLogo variant="mark" size="sm" linkTo={null} />
            </div>
            <div>
              <h2 className="text-sm font-bold text-foreground flex items-center gap-2">
                MediTra AI Clinical Intelligence
                <Badge variant="outline" className="border-primary/30 bg-primary/10 text-primary text-[10px]">
                  Evidence-First RAG
                </Badge>
              </h2>
              <p className="text-xs text-muted-foreground">
                Longitudinal reconciliation &middot; DrugBank 6.0 &middot; PubMed &middot; PMC BioC
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Visual Mechanism Explainer Button */}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowExplainer(true)}
              className="gap-1.5 border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300 hover:bg-sky-500/20 text-xs font-semibold"
            >
              <Activity className="h-3.5 w-3.5 text-sky-500" />
              <span className="hidden sm:inline">Mechanism Explainer</span>
            </Button>

            <Button 
              variant="ghost" 
              size="sm" 
              onClick={handleNewChat}
              className="md:hidden text-xs text-muted-foreground hover:text-foreground"
            >
              <Plus className="h-4 w-4" /> New
            </Button>
          </div>
        </div>

        {/* Message Stream */}
        <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6">
          <AnimatePresence initial={false}>
            {messages.map((msg, idx) => {
              const isAsst = msg.role === 'assistant'
              const hasNotFound = (msg.safety_metadata?.total_not_found_pairs ?? 0) > 0
              const hasCards = Boolean(msg.evidence_cards && msg.evidence_cards.length > 0)

              return (
                <motion.div
                  key={idx}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`flex gap-3 md:gap-4 ${isAsst ? 'justify-start' : 'justify-end'}`}
                >
                  {isAsst && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-card border border-border p-1 mt-1 shadow-xs">
                      <BrandLogo variant="mark" size="xs" linkTo={null} />
                    </div>
                  )}

                  <div className={`max-w-[94%] md:max-w-[85%] rounded-2xl p-4 md:p-5 text-sm leading-relaxed ${
                    isAsst
                      ? 'bg-card border border-border text-foreground rounded-tl-none shadow-sm'
                      : 'bg-primary text-primary-foreground rounded-tr-none shadow-md font-medium'
                  }`}>
                    {/* Assistant Message Header & Copy Action */}
                    {isAsst && (
                      <div className="mb-2.5 flex items-center justify-between gap-2 pb-2 border-b border-border/60">
                        <span className="text-[11px] font-semibold text-muted-foreground tracking-wide">
                          MediTra Clinical Assistant
                        </span>
                        {msg.content && (
                          <button
                            type="button"
                            onClick={() => handleCopyResponse(msg.content, idx)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted/40 px-2.5 py-1 text-[11px] font-medium text-muted-foreground hover:bg-muted hover:text-foreground transition-colors cursor-pointer"
                            aria-label="Copy response"
                            title="Copy response"
                          >
                            {copiedIdx === idx ? (
                              <>
                                <Check className="h-3.5 w-3.5 text-emerald-500" />
                                <span className="text-emerald-600 dark:text-emerald-400">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="h-3.5 w-3.5" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    )}

                    {/* Assistant Message: Safety Overview Bar */}
                    {isAsst && msg.safety_metadata && (
                      <SafetyOverviewBar metadata={msg.safety_metadata} />
                    )}

                    {/* Assistant Message: Not-Found Disclosure Banner */}
                    {isAsst && hasNotFound && (
                      <NotFoundDisclosureBanner />
                    )}

                    {/* Assistant Message: Interactive Evidence Cards */}
                    {isAsst && hasCards && (
                      <div className="my-4 space-y-3">
                        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-muted-foreground border-b border-border pb-1.5">
                          <Sparkles className="h-3.5 w-3.5 text-primary" />
                          <span>Interactive Evidence Cards ({msg.evidence_cards!.length})</span>
                        </div>
                        <div className="space-y-3">
                          {msg.evidence_cards!.map((card) => (
                            <EvidenceCard
                              key={card.card_id}
                              card={card}
                              matchingCitations={msg.citations}
                            />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Message Body */}
                    {isAsst ? (
                      <ClinicalMarkdownViewer content={msg.content} />
                    ) : (
                      <div className="whitespace-pre-wrap">{msg.content}</div>
                    )}

                    {/* Source Attribution Pills */}
                    {isAsst && msg.sources && msg.sources.length > 0 && (
                      <div className="mt-4 pt-3 border-t border-border flex flex-wrap items-center gap-2">
                        <span className="text-[10px] text-muted-foreground uppercase font-semibold flex items-center gap-1">
                          <Sparkles className="h-3 w-3 text-primary" /> Grounded Context:
                        </span>
                        {msg.sources.map((src, sIdx) => (
                          <span
                            key={sIdx}
                            className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium border ${
                              src.type === 'patient_record'
                                ? 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/20'
                                : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20'
                            }`}
                          >
                            <BookOpen className="h-3 w-3" />
                            {src.title}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </motion.div>
              )
            })}
          </AnimatePresence>

          {/* Quick Prompts on Fresh Chat */}
          {isInitialState && !loading && (
            <div className="mt-8 border-t border-border pt-6">
              <div className="mb-3 text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-primary" />
                <span>Featured Clinical Interaction Benchmarks</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {CLINICAL_QUICK_PROMPTS.map((qp, i) => (
                  <button
                    key={i}
                    onClick={() => executeSend(qp.prompt)}
                    className="flex flex-col items-start gap-1 rounded-xl border border-border bg-muted/40 p-3.5 text-left hover:border-primary/40 hover:bg-muted transition-all group"
                  >
                    <div className="flex items-center justify-between w-full">
                      <div className="flex items-center gap-2 font-bold text-xs text-foreground group-hover:text-primary transition-colors">
                        {qp.icon}
                        <span>{qp.title}</span>
                      </div>
                      <span className="text-[10px] px-2 py-0.5 rounded-full font-semibold bg-muted text-muted-foreground">
                        {qp.badge}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">"{qp.prompt}"</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {loading && (
            <div className="flex gap-4 items-center text-xs text-muted-foreground animate-pulse p-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-card border border-border p-1">
                <BrandLogo variant="mark" size="xs" linkTo={null} />
              </div>
              <div className="flex items-center gap-2 font-medium">
                <Loader2 className="h-4 w-4 animate-spin text-primary" />
                <span>Retrieving patient reconciliation history &amp; querying DrugBank / PubMed evidence...</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Footer Disclaimer & Input Box */}
        <div className="border-t border-border p-4 bg-muted/20">
          <form onSubmit={handleSendMessage} className="flex gap-3">
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="Ask about drug interactions (e.g., 'Can I take Aspirin with Warfarin?')..."
              disabled={loading}
              className="flex-1 rounded-xl border border-border bg-background px-4 py-3 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary transition"
            />
            <Button
              type="submit"
              disabled={loading || !inputMessage.trim()}
              className="rounded-xl bg-primary text-primary-foreground font-bold px-5 shadow-sm"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </Button>
          </form>

          <div className="mt-2 text-center text-[11px] text-muted-foreground flex items-center justify-center gap-1.5">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
            <span>
              MediTra AI outputs are clinical decision support aids and do not replace professional medical judgment.
            </span>
          </div>
        </div>
      </div>

      {/* Clinical Mechanism Explainer Modal View */}
      <AnimatePresence>
        {showExplainer && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setShowExplainer(false)}
              className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="relative max-h-[90vh] w-full max-w-5xl overflow-y-auto rounded-3xl z-10"
            >
              <div className="sticky top-2 right-2 z-20 flex justify-end p-2 pointer-events-none">
                <button
                  onClick={() => setShowExplainer(false)}
                  className="pointer-events-auto rounded-full bg-card/90 p-2 text-muted-foreground hover:text-foreground border border-border shadow-md"
                  aria-label="Close explainer"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <ClinicalMechanismExplainer compact />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Delete Consultation Confirmation Modal */}
      <ConfirmationModal
        isOpen={Boolean(threadToDelete)}
        title="Delete Consultation History"
        description="Are you sure you want to permanently delete this clinical consultation? Evidence cards and citations linked to this session will be removed from your history."
        confirmText="Delete History"
        cancelText="Cancel"
        variant="danger"
        loading={deletingThread}
        onConfirm={confirmDeleteThread}
        onCancel={() => setThreadToDelete(null)}
      />
    </div>
  )
}
