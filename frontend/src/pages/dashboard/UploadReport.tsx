import { useState, useCallback, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, FileText, X, CheckCircle2, AlertCircle, Image, RefreshCw, WifiOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useToast } from '@/hooks/useToast'
import { apiClient } from '@/services/apiClient'
import { formatFileSize } from '@/lib/utils'
import type { ProcessingErrorDetail, ReportStatusResponse } from '@/types/health'

const ALLOWED_TYPES = ['application/pdf', 'image/jpeg', 'image/jpg', 'image/png']
const MAX_SIZE = 20 * 1024 * 1024 // 20 MB

interface SelectedFile {
  file: File
  preview?: string
  error?: string
}

const getFileIcon = (type: string) => {
  if (type === 'application/pdf') return FileText
  return Image
}

const STAGE_LABELS: Record<string, string> = {
  uploaded: 'Uploaded report',
  validating: 'Validating document layout...',
  pdf_conversion: 'Converting PDF to images...',
  layout_detection: 'Detecting document layout...',
  cropping: 'Cropping detected sections...',
  crop_regions: 'Cropping detected sections...',
  ocr: 'Extracting OCR text (PaddleOCR-VL)...',
  cleaning: 'Cleaning and assembling OCR text...',
  entity_extraction: 'Extracting medical entities (Bio_ClinicalBERT)...',
  standardization: 'Standardizing medical entities (ICD-11, RxNorm, LOINC)...',
  knowledge_graph: 'Constructing patient knowledge graph...',
  saving: 'Saving final report to MongoDB...',
  analysis: 'Generating medical analysis...',
  completed: 'Processing Complete',
  failed: 'Processing Failed',
}

const UploadReport = () => {
  const { toast } = useToast()
  const [selectedFiles, setSelectedFiles] = useState<SelectedFile[]>([])
  const [uploading, setUploading] = useState(false)
  const [fileStatuses, setFileStatuses] = useState<Record<string, {
    status: 'idle' | 'uploading' | 'processing' | 'processed' | 'failed'
    progress: number
    reportId?: string
    error?: string
    errorDetails?: ProcessingErrorDetail | null
    stage?: string
    isNetworkError?: boolean
  }>>({})
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  
  // Track active polling timers to prevent leaks
  const pollingTimeouts = useRef<Record<string, NodeJS.Timeout>>({})

  // Clear active timeouts when component unmounts
  useEffect(() => {
    return () => {
      Object.values(pollingTimeouts.current).forEach(clearTimeout)
    }
  }, [])

  const validateAndAdd = useCallback((files: FileList | File[]) => {
    const arr = Array.from(files)
    const validated: SelectedFile[] = arr.map((file) => {
      if (!ALLOWED_TYPES.includes(file.type)) {
        return { file, error: 'Unsupported file type. Use PDF, JPG, or PNG.' }
      }
      if (file.size > MAX_SIZE) {
        return { file, error: `File too large. Maximum size is 20 MB.` }
      }
      const preview =
        file.type.startsWith('image/') ? URL.createObjectURL(file) : undefined
      return { file, preview }
    })
    setSelectedFiles((prev) => {
      const existing = new Set(prev.map((f) => f.file.name + f.file.size))
      const newFiles = validated.filter((v) => !existing.has(v.file.name + v.file.size))
      
      setFileStatuses((prevStatuses) => {
        const next = { ...prevStatuses }
        newFiles.forEach((v) => {
          if (!v.error) {
            next[v.file.name] = { status: 'idle', progress: 0 }
          }
        })
        return next
      })

      return [...prev, ...newFiles]
    })
  }, [])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setIsDragging(false)
      validateAndAdd(e.dataTransfer.files)
    },
    [validateAndAdd],
  )

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = () => setIsDragging(false)

  const removeFile = (index: number) => {
    const fileItem = selectedFiles[index]
    setSelectedFiles((prev) => {
      const updated = [...prev]
      if (updated[index].preview) URL.revokeObjectURL(updated[index].preview!)
      updated.splice(index, 1)
      return updated
    })
    setFileStatuses((prev) => {
      const next = { ...prev }
      delete next[fileItem.file.name]
      return next
    })
    
    // Clean up timeout if active
    const filename = fileItem.file.name
    if (pollingTimeouts.current[filename]) {
      clearTimeout(pollingTimeouts.current[filename])
      delete pollingTimeouts.current[filename]
    }
  }

  const handleRetry = async (filename: string, reportId: string) => {
    try {
      setFileStatuses((prev) => ({
        ...prev,
        [filename]: { status: 'processing', progress: 15, reportId, stage: 'validating', error: undefined, errorDetails: null }
      }))
      await apiClient.post(`/process-report/${reportId}`)
      toast({ title: 'Retrying Processing', description: `Restarted processing for ${filename}.` })
      pollStatus(filename, reportId)
    } catch (err: any) {
      toast({ variant: 'destructive', title: 'Retry Failed', description: err.message || 'Could not retry report processing.' })
    }
  }

  const pollStatus = (filename: string, reportId: string) => {
    let networkFailures = 0

    const check = async () => {
      try {
        const res = await apiClient.get<ReportStatusResponse>(
          `/report/${reportId}/status`
        )
        networkFailures = 0
        const { status, stage, progress, error, error_details } = res.data

        if (status === 'processed') {
          setFileStatuses((prev) => ({
            ...prev,
            [filename]: { status: 'processed', progress: 100, reportId }
          }))
          toast({ title: 'Processing Complete', description: `${filename} has been processed successfully.` })
          delete pollingTimeouts.current[filename]
        } else if (status === 'failed') {
          setFileStatuses((prev) => ({
            ...prev,
            [filename]: {
              status: 'failed',
              progress: 100,
              reportId,
              error: error || 'An unknown error occurred.',
              errorDetails: error_details || null,
              stage
            }
          }))
          toast({ variant: 'destructive', title: 'Processing Failed', description: `${filename} failed: ${error || 'Unknown error'}` })
          delete pollingTimeouts.current[filename]
        } else {
          // Update details and schedule next poll
          setFileStatuses((prev) => ({
            ...prev,
            [filename]: { status: 'processing', progress, reportId, stage }
          }))
          pollingTimeouts.current[filename] = setTimeout(check, 2000)
        }
      } catch (err: any) {
        networkFailures++
        const isNetwork = !err.response || err.message?.includes('Network') || err.message?.includes('network')
        if (networkFailures >= 4 && isNetwork) {
          setFileStatuses((prev) => ({
            ...prev,
            [filename]: {
              status: 'failed',
              progress: 0,
              reportId,
              error: 'Failed to communicate with MediTra API server.',
              isNetworkError: true
            }
          }))
          toast({
            variant: 'destructive',
            title: 'Network / API Error',
            description: 'Could not connect to FastAPI server. Check your network connection.'
          })
          delete pollingTimeouts.current[filename]
        } else {
          pollingTimeouts.current[filename] = setTimeout(check, 2500)
        }
      }
    }

    pollingTimeouts.current[filename] = setTimeout(check, 2000)
  }

  const handleUpload = async () => {
    const valid = selectedFiles.filter((f) => !f.error && fileStatuses[f.file.name]?.status === 'idle')
    if (valid.length === 0) return

    setUploading(true)
    
    // Set status of files being uploaded to uploading
    setFileStatuses((prev) => {
      const next = { ...prev }
      valid.forEach((sf) => {
        next[sf.file.name] = { status: 'uploading', progress: 0 }
      })
      return next
    })

    const results = await Promise.allSettled(
      valid.map(async ({ file }) => {
        const formData = new FormData()
        formData.append('file', file)
        
        const res = await apiClient.post<{ success: boolean; report_id: string; message: string }>(
          '/upload', 
          formData, 
          {
            headers: { 'Content-Type': 'multipart/form-data' },
            onUploadProgress: (e) => {
              const pct = Math.round(((e.loaded ?? 0) / (e.total ?? 1)) * 100)
              setFileStatuses((prev) => ({
                ...prev,
                [file.name]: { status: 'uploading', progress: pct }
              }))
            },
          }
        )

        const { report_id } = res.data

        // Set status to processing, stage uploaded, progress 10
        setFileStatuses((prev) => ({
          ...prev,
          [file.name]: { status: 'processing', progress: 10, reportId: report_id, stage: 'uploaded' }
        }))

        // Start polling status
        pollStatus(file.name, report_id)
      })
    )

    const succeeded = results.filter((r) => r.status === 'fulfilled').length
    const failed = results.filter((r) => r.status === 'rejected').length

    if (succeeded > 0) {
      toast({ title: `${succeeded} report${succeeded > 1 ? 's' : ''} uploaded`, description: 'Your files are being processed.' })
    }
    if (failed > 0) {
      toast({ variant: 'destructive', title: `${failed} upload${failed > 1 ? 's' : ''} failed`, description: 'Please try again.' })
      
      // Update failed uploads
      valid.forEach((sf, index) => {
        if (results[index].status === 'rejected') {
          setFileStatuses((prev) => ({
            ...prev,
            [sf.file.name]: { status: 'failed', progress: 0, error: 'Upload failed' }
          }))
        }
      })
    }
    setUploading(false)
  }

  const validCount = selectedFiles.filter((f) => !f.error && fileStatuses[f.file.name]?.status === 'idle').length

  return (
    <div className="mx-auto max-w-3xl p-6 space-y-6">
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white tracking-tight">Upload Medical Report</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Upload PDF, JPG, or PNG files up to 20 MB each.
        </p>
      </motion.div>

      {/* Drop zone */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => fileInputRef.current?.click()}
        className={`relative flex cursor-pointer flex-col items-center justify-center gap-4 rounded-2xl border-2 border-dashed p-12 transition-all duration-200 shadow-xs ${
          isDragging
            ? 'border-meditra-500 bg-meditra-500/10 scale-[1.01]'
            : 'border-slate-300 dark:border-white/15 bg-white dark:bg-white/[0.02] hover:border-slate-400 dark:hover:border-white/30 hover:bg-slate-50/80 dark:hover:bg-white/[0.04]'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.jpg,.jpeg,.png"
          multiple
          className="hidden"
          onChange={(e) => e.target.files && validateAndAdd(e.target.files)}
        />
        <div
          className={`flex h-16 w-16 items-center justify-center rounded-2xl transition-colors ${
            isDragging ? 'bg-meditra-500/20' : 'bg-slate-100 dark:bg-white/5'
          }`}
        >
          <Upload className={`h-8 w-8 transition-colors ${isDragging ? 'text-meditra-600 dark:text-meditra-400' : 'text-slate-400 dark:text-white/30'}`} />
        </div>
        <div className="text-center">
          <p className="font-semibold text-slate-900 dark:text-white">
            {isDragging ? 'Drop files here' : 'Drag & drop files here'}
          </p>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            or <span className="text-meditra-600 dark:text-meditra-400 font-semibold">click to browse</span>
          </p>
        </div>
        <div className="flex gap-3">
          {['PDF', 'JPG', 'PNG'].map((type) => (
            <span
              key={type}
              className="rounded-lg border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-white/5 px-2.5 py-1 text-xs font-medium text-slate-600 dark:text-white/50"
            >
              {type}
            </span>
          ))}
          <span className="rounded-lg border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-white/5 px-2.5 py-1 text-xs font-medium text-slate-600 dark:text-white/50">
            Max 20 MB
          </span>
        </div>
      </motion.div>

      {/* File list */}
      <AnimatePresence>
        {selectedFiles.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="space-y-3"
          >
            <p className="text-sm font-semibold text-slate-600 dark:text-slate-400">
              {selectedFiles.length} file{selectedFiles.length > 1 ? 's' : ''} selected
            </p>
            {selectedFiles.map((sf, i) => {
              const FileIcon = getFileIcon(sf.file.type)
              const fileStatus = fileStatuses[sf.file.name] || { status: 'idle', progress: 0 }
              const progress = fileStatus.progress
              const statusText = fileStatus.status === 'processing'
                ? (STAGE_LABELS[fileStatus.stage || ''] || 'Processing...')
                : fileStatus.status === 'processed'
                ? 'Processing Complete'
                : fileStatus.status === 'failed'
                ? `Failed: ${fileStatus.error || 'Unknown error'}`
                : sf.error

              return (
                <motion.div
                  key={sf.file.name + i}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 10 }}
                  transition={{ delay: i * 0.05 }}
                  className={`relative overflow-hidden rounded-xl border p-4 shadow-xs ${
                    sf.error || fileStatus.status === 'failed'
                      ? 'border-red-500/30 bg-red-500/5'
                      : 'border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.03]'
                  }`}
                >
                  <div className="flex items-center gap-4">
                    {sf.preview ? (
                      <img
                        src={sf.preview}
                        alt={sf.file.name}
                        className="h-10 w-10 rounded-lg object-cover"
                      />
                    ) : (
                      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-meditra-500/10">
                        <FileIcon className="h-5 w-5 text-meditra-600 dark:text-meditra-400" />
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-slate-900 dark:text-white">{sf.file.name}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400">{formatFileSize(sf.file.size)}</p>
                      {statusText && (
                        <p className={`mt-0.5 flex items-center gap-1 text-xs ${
                          sf.error || fileStatus.status === 'failed'
                            ? 'text-red-500'
                            : fileStatus.status === 'processed'
                            ? 'text-emerald-600 dark:text-green-400 font-medium'
                            : fileStatus.status === 'processing'
                            ? 'text-purple-600 dark:text-purple-400'
                            : 'text-slate-500 dark:text-slate-400'
                        }`}>
                          {fileStatus.status === 'processing' && (
                            <span className="h-1.5 w-1.5 animate-ping rounded-full bg-purple-500 inline-block mr-1"></span>
                          )}
                          {statusText}
                        </p>
                      )}
                    </div>
                    {fileStatus.status === 'processed' ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-green-400" />
                    ) : fileStatus.status === 'failed' ? (
                      <AlertCircle className="h-5 w-5 text-rose-500" />
                    ) : fileStatus.status === 'processing' ? (
                      <div className="h-5 w-5 animate-spin rounded-full border-2 border-purple-500 border-t-transparent" />
                    ) : fileStatus.status === 'uploading' && progress === 100 ? (
                      <div className="h-5 w-5 animate-spin rounded-full border-2 border-meditra-500 border-t-transparent" />
                    ) : (
                      <button
                        onClick={() => removeFile(i)}
                        className="flex h-7 w-7 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white transition-colors"
                        disabled={uploading || fileStatus.status === 'uploading'}
                        aria-label="Remove file"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    )}
                  </div>

                  {/* Progress bar */}
                  {fileStatus.status !== 'idle' && fileStatus.status !== 'processed' && fileStatus.status !== 'failed' && progress !== undefined && (
                    <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-white/10">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${progress}%` }}
                        className={`h-full rounded-full ${
                          fileStatus.status === 'processing' ? 'bg-purple-500' : 'bg-meditra-500'
                        }`}
                      />
                    </div>
                  )}

                  {/* Diagnostic Failure Details Panel */}
                  {fileStatus.status === 'failed' && (
                    <div className="mt-3 rounded-lg border border-red-200 dark:border-red-500/20 bg-red-50 dark:bg-red-950/20 p-3 text-xs space-y-2">
                      <div className="flex items-center justify-between text-red-700 dark:text-red-300 font-semibold">
                        <span className="flex items-center gap-1.5">
                          <AlertCircle className="w-4 h-4 text-red-500 dark:text-red-400" />
                          Report processing failed
                        </span>
                        {fileStatus.errorDetails?.retryable !== false && !fileStatus.isNetworkError && fileStatus.reportId && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 px-2.5 text-xs border-red-300 dark:border-red-500/30 text-red-700 dark:text-red-300 hover:bg-red-100 dark:hover:bg-red-500/10 hover:text-red-900 dark:hover:text-white"
                            onClick={() => handleRetry(sf.file.name, fileStatus.reportId!)}
                          >
                            <RefreshCw className="w-3 h-3 mr-1" />
                            Retry Processing
                          </Button>
                        )}
                      </div>

                      {fileStatus.isNetworkError ? (
                        <div className="text-amber-700 dark:text-amber-300/80 flex items-center gap-2 pt-1 font-medium">
                          <WifiOff className="w-4 h-4 text-amber-500 shrink-0" />
                          <span>Connection to server failed. Unable to reach FastAPI backend. Check your network or API status.</span>
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-x-4 gap-y-1.5 text-slate-700 dark:text-white/70 pt-1">
                          {fileStatus.errorDetails?.workflow?.name && (
                            <div>
                              <span className="text-slate-500 dark:text-white/40">Workflow: </span>
                              <span className="font-mono text-slate-900 dark:text-white/90">{fileStatus.errorDetails.workflow.name}</span>
                            </div>
                          )}
                          {fileStatus.errorDetails?.node?.name && (
                            <div>
                              <span className="text-slate-500 dark:text-white/40">Node: </span>
                              <span className="font-mono text-slate-900 dark:text-white/90">{fileStatus.errorDetails.node.name}</span>
                              {fileStatus.errorDetails.node.type && (
                                <span className="text-slate-400 dark:text-white/30 text-[10px] ml-1">({fileStatus.errorDetails.node.type})</span>
                              )}
                            </div>
                          )}
                          <div>
                            <span className="text-slate-500 dark:text-white/40">Stage: </span>
                            <span className="text-slate-900 dark:text-white/90 font-medium">
                              {STAGE_LABELS[fileStatus.errorDetails?.stage || fileStatus.stage || ''] || fileStatus.errorDetails?.stage || fileStatus.stage || 'Processing'}
                            </span>
                          </div>
                          <div>
                            <span className="text-slate-500 dark:text-white/40">Report ID: </span>
                            <span className="font-mono text-slate-700 dark:text-white/70">{fileStatus.reportId || 'N/A'}</span>
                          </div>
                          <div className="md:col-span-2 pt-1">
                            <span className="text-slate-500 dark:text-white/40">Error: </span>
                            <span className="text-rose-600 dark:text-red-300 font-medium">{fileStatus.errorDetails?.message || fileStatus.error}</span>
                          </div>
                          {fileStatus.errorDetails?.details && fileStatus.errorDetails.details !== fileStatus.errorDetails.message && (
                            <div className="md:col-span-2 text-[11px] text-slate-500 dark:text-white/40 italic">
                              Diagnostic: {fileStatus.errorDetails.details}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </motion.div>
              )
            })}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Upload button */}
      {validCount > 0 && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <Button
            variant="gradient"
            className="w-full"
            size="lg"
            loading={uploading}
            onClick={handleUpload}
          >
            <Upload className="mr-2 h-4 w-4" />
            Upload {validCount} Report{validCount > 1 ? 's' : ''}
          </Button>
        </motion.div>
      )}
    </div>
  )
}

export default UploadReport
