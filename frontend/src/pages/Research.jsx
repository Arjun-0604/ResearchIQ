import React, { useState, useEffect, lazy, Suspense } from 'react'
import {
  FlaskConical,
  Search,
  Sparkles,
  FileText,
  Globe,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Clock,
  ArrowRight,
  ListChecks,
  Quote,
  Download,
  ExternalLink,
} from 'lucide-react'
import { researchService } from '../services/research'
import { documentService } from '../services/documents'
import { LoadingState } from '../components/LoadingState'
import { EmptyState } from '../components/EmptyState'
import { useToast } from '../components/Toast'

// Code-split PDF Viewer to keep initial application bundle size minimal
const PDFViewerModal = lazy(() =>
  import('../components/PDFViewerModal').then((m) => ({
    default: m.PDFViewerModal,
  }))
)

export const Research = () => {
  const toast = useToast()

  const [question, setQuestion] = useState('')
  const [mode, setMode] = useState('documents') // 'documents' or 'deep'
  const [documents, setDocuments] = useState([])
  const [selectedDocIds, setSelectedDocIds] = useState([])
  const [tasks, setTasks] = useState([])
  const [activeTask, setActiveTask] = useState(null)
  const [running, setRunning] = useState(false)
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)

  const [viewerState, setViewerState] = useState({
    isOpen: false,
    documentId: null,
    documentTitle: '',
    initialPage: 1,
    passageText: '',
    anchorPhrase: '',
    claim: '',
    status: 'supported',
    confidence: 100,
  })

  const handleOpenPDFViewer = ({
    documentId,
    documentTitle,
    page = 1,
    passageText = '',
    anchorPhrase = '',
    claim = '',
    status = 'supported',
    confidence = 100,
  }) => {
    if (!documentId) {
      toast.error('Document reference is not available.')
      return
    }
    setViewerState({
      isOpen: true,
      documentId,
      documentTitle: documentTitle || 'Document',
      initialPage: Number(page) || 1,
      passageText: passageText || '',
      anchorPhrase: anchorPhrase || '',
      claim: claim || '',
      status: status || 'supported',
      confidence: confidence || 100,
    })
  }

  const handleClosePDFViewer = () => {
    setViewerState((prev) => ({ ...prev, isOpen: false }))
  }

  const handleExport = async (format) => {
    if (!activeTask?.id) return
    try {
      setExporting(true)
      await researchService.downloadExport(activeTask.id, format)
      toast.success(`Exported report as ${format.toUpperCase()}`)
    } catch {
      toast.error('Failed to export research report.')
    } finally {
      setExporting(false)
    }
  }

  const steps = [
    'Understanding question & query analysis',
    'Searching vector store documents',
    'Gathering cross-document & web evidence',
    'Aggregating cross-source evidence',
    'Synthesizing multi-agent insights',
    'Checking citations & source veracity',
    'Generating final structured research report',
  ]
  const [currentStepIndex, setCurrentStepIndex] = useState(0)

  const attachSSEListener = (taskId) => {
    setRunning(true)
    researchService.listenEvents(
      taskId,
      (event) => {
        if (event.step_index !== undefined) {
          setCurrentStepIndex(Math.min(steps.length - 1, Math.max(0, event.step_index - 1)))
        }
        if (event.result) {
          setActiveTask((prev) => ({ ...(prev || {}), ...event, result: event.result }))
        }
        if (event.status === 'failed' && event.error) {
          toast.error(`Research failed: ${event.error}`)
          setRunning(false)
        }
      },
      async () => {
        try {
          const finalTask = await researchService.get(taskId)
          setActiveTask(finalTask)
          setTasks((prev) => [finalTask, ...prev.filter((t) => t.id !== taskId)])
          setCurrentStepIndex(steps.length - 1)
          toast.success('Research synthesis completed!')
        } catch {
          // ignore
        } finally {
          setRunning(false)
        }
      },
      (err) => {
        toast.error(err.message || 'Disconnected from research event stream.')
        setRunning(false)
      }
    )
  }

  useEffect(() => {
    const initData = async () => {
      try {
        const [docs, taskList] = await Promise.all([
          documentService.list().catch(() => []),
          researchService.list().catch(() => []),
        ])
        setDocuments(docs)
        setTasks(taskList)
        if (taskList.length > 0) {
          setActiveTask(taskList[0])
          // Auto-resume live SSE connection if most recent task is currently running
          if (taskList[0].status === 'running') {
            attachSSEListener(taskList[0].id)
          }
        }
      } catch {
        toast.error('Failed to load research data.')
      } finally {
        setLoading(false)
      }
    }
    initData()
  }, [])

  const handleToggleDoc = (id) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    )
  }

  const handleStartResearch = async (e) => {
    e.preventDefault()
    if (!question.trim()) {
      toast.error('Please enter a research question.')
      return
    }

    try {
      setRunning(true)
      setCurrentStepIndex(0)
      setActiveTask(null)

      const res = await researchService.start({
        question: question.trim(),
        document_ids: selectedDocIds,
        mode,
      })

      // Real-time backend-driven progress via SSE
      attachSSEListener(res.id)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to start research task.')
      setRunning(false)
    }
  }

  if (loading) {
    return <LoadingState message="Loading research workspace..." />
  }

  const result = activeTask?.result || {}

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
          <FlaskConical className="w-6 h-6 text-blue-600" />
          <span>AI Research Workspace</span>
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Perform multi-step agentic research workflows with LangGraph, dynamic tool routing, and citation verification.
        </p>
      </div>

      {/* Research Form Box */}
      <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
        <form onSubmit={handleStartResearch} className="space-y-6">
          {/* Question Input */}
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
              Research Question or Hypothesis
            </label>
            <textarea
              rows={3}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., How does the attention mechanism in Transformers compare to traditional RNNs regarding memory complexity and gradient vanishing?"
              className="w-full p-4 bg-slate-50 border border-slate-200 rounded-2xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white transition-all"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Document Scope Selection */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider">
                  Target Documents ({selectedDocIds.length} Selected)
                </label>
                {selectedDocIds.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSelectedDocIds([])}
                    className="text-xs text-blue-600 hover:underline"
                  >
                    Clear selection
                  </button>
                )}
              </div>
              <div className="max-h-44 overflow-y-auto p-3 bg-slate-50 border border-slate-200 rounded-2xl space-y-1.5">
                {documents.length === 0 ? (
                  <p className="text-xs text-slate-400 italic p-2">No documents available</p>
                ) : (
                  documents.map((doc) => (
                    <label
                      key={doc.id}
                      className="flex items-center gap-2.5 p-2 rounded-xl text-xs hover:bg-white cursor-pointer transition-colors"
                    >
                      <input
                        type="checkbox"
                        checked={selectedDocIds.includes(doc.id)}
                        onChange={() => handleToggleDoc(doc.id)}
                        className="w-4 h-4 rounded text-blue-600 focus:ring-blue-500 border-slate-300"
                      />
                      <span className="truncate font-medium text-slate-700" title={doc.original_filename}>
                        {doc.original_filename}
                      </span>
                    </label>
                  ))
                )}
              </div>
              {selectedDocIds.length === 0 && (
                <div className="mt-2 p-2.5 rounded-xl bg-blue-50/70 border border-blue-200/60 text-[11px] text-blue-800 leading-relaxed">
                  <span className="font-semibold">Notice:</span>{' '}
                  {mode === 'deep'
                    ? 'No specific documents selected. Deep mode will retrieve evidence exclusively from live web search.'
                    : 'No specific documents selected. Document mode will query across all indexed documents in your knowledge base.'}
                </div>
              )}
            </div>

            {/* Mode & Action */}
            <div className="flex flex-col justify-between space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
                  Research Engine Mode
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <div
                    onClick={() => setMode('documents')}
                    className={`p-3.5 rounded-2xl border cursor-pointer text-xs font-medium transition-all ${
                      mode === 'documents'
                        ? 'border-blue-600 bg-blue-50/50 text-blue-900 ring-2 ring-blue-100'
                        : 'border-slate-200 hover:border-slate-300 text-slate-600'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1 text-slate-900 font-semibold">
                      <FileText className="w-4 h-4 text-blue-600" />
                      <span>Documents Only</span>
                    </div>
                    <p className="text-[11px] text-slate-500">Fast vector search across your indexed documents.</p>
                  </div>

                  <div
                    onClick={() => setMode('deep')}
                    className={`p-3.5 rounded-2xl border cursor-pointer text-xs font-medium transition-all ${
                      mode === 'deep'
                        ? 'border-indigo-600 bg-indigo-50/50 text-indigo-900 ring-2 ring-indigo-100'
                        : 'border-slate-200 hover:border-slate-300 text-slate-600'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1 text-slate-900 font-semibold">
                      <Globe className="w-4 h-4 text-indigo-600" />
                      <span>Deep Research</span>
                    </div>
                    <p className="text-[11px] text-slate-500">Autonomous LangGraph routing + web retrieval synthesis.</p>
                  </div>
                </div>
              </div>

              <button
                type="submit"
                disabled={running || !question.trim()}
                className="w-full flex items-center justify-center gap-2 py-3.5 px-6 rounded-2xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-lg shadow-blue-600/20 disabled:opacity-50 transition-all"
              >
                {running ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Executing LangGraph Workflow...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4" />
                    <span>Launch Research Agent</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </form>

        {/* Live Progress Flow */}
        {running && (
          <div className="mt-8 p-6 rounded-2xl bg-slate-50 border border-slate-200 space-y-4">
            <h4 className="text-xs font-semibold text-slate-600 uppercase tracking-wider flex items-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-blue-600" />
              <span>Live Agent Workflow</span>
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {steps.map((step, idx) => (
                <div
                  key={idx}
                  className={`p-3 rounded-xl border text-xs flex items-center gap-2.5 transition-all ${
                    idx < currentStepIndex
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : idx === currentStepIndex
                      ? 'bg-blue-50 border-blue-300 text-blue-900 font-semibold animate-pulse'
                      : 'bg-white border-slate-200 text-slate-400'
                  }`}
                >
                  {idx < currentStepIndex ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                  ) : idx === currentStepIndex ? (
                    <Loader2 className="w-4 h-4 animate-spin text-blue-600 flex-shrink-0" />
                  ) : (
                    <div className="w-4 h-4 rounded-full border border-slate-300 flex-shrink-0" />
                  )}
                  <span className="truncate">{step}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Research Output & History */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Results Panel */}
        <div className="lg:col-span-2 space-y-6">
          {activeTask ? (
            <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
              <div className="border-b border-slate-100 pb-4 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                <div>
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200 uppercase tracking-wider">
                    Report Dossier
                  </span>
                  <h2 className="text-xl font-bold text-slate-900 mt-2">{activeTask.question}</h2>
                  <p className="text-xs text-slate-400 mt-1">
                    Completed on {new Date(activeTask.created_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  <button
                    type="button"
                    onClick={() => handleExport('pdf')}
                    disabled={exporting}
                    aria-label="Export PDF"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-rose-500"
                    title="Export as PDF Document"
                  >
                    <Download className="w-3.5 h-3.5 text-rose-600" />
                    <span>PDF</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExport('docx')}
                    disabled={exporting}
                    aria-label="Export DOCX"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-blue-500"
                    title="Export as Word Document"
                  >
                    <Download className="w-3.5 h-3.5 text-blue-600" />
                    <span>DOCX</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExport('md')}
                    disabled={exporting}
                    aria-label="Export Markdown"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-slate-500"
                    title="Export as Markdown"
                  >
                    <Download className="w-3.5 h-3.5 text-slate-600" />
                    <span>Markdown</span>
                  </button>
                </div>
              </div>

              {/* Summary */}
              {(result.executive_summary || result.summary) && (
                <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                  <h3 className="text-xs font-semibold uppercase text-indigo-600 tracking-wider mb-2">
                    Executive Summary
                  </h3>
                  <p className="text-slate-800 text-sm leading-relaxed">{result.executive_summary || result.summary}</p>
                </div>
              )}

              {/* Sub-Questions Decomposition */}
              {((result.sub_questions && result.sub_questions.length > 0) || (activeTask.sub_questions && activeTask.sub_questions.length > 0)) && (
                <div className="p-4 rounded-2xl bg-blue-50/50 border border-blue-200">
                  <h3 className="text-xs font-semibold uppercase text-blue-900 tracking-wider mb-2 flex items-center gap-1.5">
                    <ListChecks className="w-4 h-4 text-blue-600" />
                    <span>Decomposed Research Inquiries</span>
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {(result.sub_questions || activeTask.sub_questions).map((sq, idx) => (
                      <span key={idx} className="px-3 py-1 bg-white rounded-lg text-xs font-medium text-blue-800 border border-blue-200 shadow-sm flex items-center gap-1.5">
                        <span className="w-4 h-4 rounded-full bg-blue-100 text-blue-700 text-[10px] font-bold flex items-center justify-center">
                          {idx + 1}
                        </span>
                        <span>{sq}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Citation Verification Score */}
              {result.verification_score !== undefined && (
                <div className="p-4 rounded-2xl bg-indigo-50/60 border border-indigo-200 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold text-sm shadow-sm">
                      {result.verification_score}%
                    </div>
                    <div>
                      <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-900">
                        Citation Fidelity Score
                      </h4>
                      <p className="text-xs text-indigo-700 mt-0.5">
                        {result.verification_score >= 80
                          ? 'High empirical alignment with source literature'
                          : 'Moderate verification alignment with retrieved evidence'}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* Key Findings */}
              {result.key_findings && Array.isArray(result.key_findings) && result.key_findings.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-600 tracking-wider mb-3 flex items-center gap-1.5">
                    <ListChecks className="w-4 h-4 text-blue-600" />
                    <span>Key Empirical Findings</span>
                  </h3>
                  <ul className="space-y-2">
                    {result.key_findings.map((f, idx) => (
                      <li
                        key={idx}
                        className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-sm text-slate-700 flex items-start gap-2.5"
                      >
                        <span className="w-5 h-5 rounded-full bg-blue-100 text-blue-700 text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">
                          {idx + 1}
                        </span>
                        <span>{f}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Detailed Analysis */}
              {result.detailed_analysis && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-600 tracking-wider mb-2">
                    Detailed Synthesis & Analysis
                  </h3>
                  <div className="p-5 rounded-2xl bg-white border border-slate-200 text-slate-700 text-sm whitespace-pre-line leading-relaxed shadow-sm">
                    {result.detailed_analysis}
                  </div>
                </div>
              )}

              {/* Conclusion */}
              {result.conclusion && (
                <div className="p-5 rounded-2xl bg-emerald-50/50 border border-emerald-200">
                  <h3 className="text-xs font-semibold uppercase text-emerald-900 tracking-wider mb-2">
                    Conclusion
                  </h3>
                  <p className="text-slate-800 text-sm leading-relaxed">{result.conclusion}</p>
                </div>
              )}

              {/* Verified Claims & Citation Provenance Breakdown */}
              {((result.claims && result.claims.length > 0) || (result.verification?.claims && result.verification.claims.length > 0)) && (
                <div className="space-y-3 pt-2">
                  <h3 className="text-xs font-semibold uppercase text-slate-600 tracking-wider flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4 text-indigo-600" />
                      <span>Empirical Claim-Level Veracity & Provenance</span>
                    </span>
                    <span className="text-[11px] font-normal text-slate-400">
                      Click any citation to inspect PDF passage
                    </span>
                  </h3>
                  <div className="space-y-2.5">
                    {(result.claims || result.verification?.claims).map((c, idx) => (
                      <div
                        key={idx}
                        className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs space-y-2.5 hover:border-slate-300 transition-all"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <p className="text-slate-800 leading-relaxed font-medium">{c.claim}</p>
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider flex-shrink-0 border ${
                              c.status === 'supported'
                                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                : c.status === 'partially_supported'
                                ? 'bg-amber-50 text-amber-700 border-amber-200'
                                : 'bg-rose-50 text-rose-700 border-rose-200'
                            }`}
                          >
                            {c.status.replace('_', ' ')} ({Math.round(c.confidence <= 1 ? c.confidence * 100 : c.confidence)}%)
                          </span>
                        </div>
                        {c.document_id && (
                          <div className="pt-2.5 border-t border-slate-200/70 flex flex-wrap items-center justify-between gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                handleOpenPDFViewer({
                                  documentId: c.document_id,
                                  documentTitle: c.source_document || 'Document',
                                  page: c.source_page || 1,
                                  passageText: c.passage_text || c.source_excerpt || '',
                                  anchorPhrase: c.anchor_phrase || '',
                                  claim: c.claim,
                                  status: c.status,
                                  confidence: c.confidence,
                                })
                              }
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold text-xs border border-blue-200 transition-colors cursor-pointer group shadow-sm"
                              title="Click to view and highlight cited passage in PDF"
                            >
                              <FileText className="w-3.5 h-3.5 text-blue-600 group-hover:scale-110 transition-transform" />
                              <span>
                                Open {c.source_document || 'Document'} (p. {c.source_page || 1})
                              </span>
                              <ExternalLink className="w-3 h-3 text-blue-500 opacity-70 group-hover:opacity-100" />
                            </button>
                            <span className="text-[11px] text-slate-400 italic">
                              Visual passage provenance available
                            </span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Sources */}
              {result.sources && Array.isArray(result.sources) && result.sources.length > 0 && (
                <div className="pt-4 border-t border-slate-100">
                  <h3 className="text-xs font-semibold uppercase text-slate-400 tracking-wider mb-3 flex items-center gap-1.5">
                    <Quote className="w-4 h-4" />
                    <span>Evidence Sources ({result.sources.length})</span>
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {result.sources.map((s, idx) => {
                      const isObj = typeof s === 'object' && s !== null
                      const srcName = isObj ? (s.source_name || s.title || s.url) : String(s)
                      const srcType = isObj ? s.type : 'document'
                      const url = isObj ? s.url : null
                      const docId = isObj ? s.document_id : null

                      if (url) {
                        return (
                          <a
                            key={idx}
                            href={url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 hover:bg-emerald-100 rounded-lg text-xs font-medium text-emerald-800 border border-emerald-200 transition-colors"
                            title={`Open web source: ${url}`}
                          >
                            <Globe className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                            <span className="truncate max-w-xs">{srcName}</span>
                          </a>
                        )
                      }

                      if (srcType === 'document' && docId) {
                        return (
                          <button
                            key={idx}
                            type="button"
                            onClick={() =>
                              handleOpenPDFViewer({
                                documentId: docId,
                                documentTitle: s.document || s.source_name || 'Document',
                                page: s.page || 1,
                                passageText: s.passage_text || '',
                                anchorPhrase: s.anchor_phrase || '',
                                status: 'supported',
                                confidence: 95,
                              })
                            }
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 hover:bg-blue-100 rounded-lg text-xs font-medium text-blue-800 border border-blue-200 transition-colors cursor-pointer group"
                            title={`Open PDF at page ${s.page || 1} to inspect source provenance`}
                          >
                            <FileText className="w-3.5 h-3.5 text-blue-600 flex-shrink-0 group-hover:scale-110 transition-transform" />
                            <span>{srcName}</span>
                            <ExternalLink className="w-3 h-3 text-blue-500 opacity-60 group-hover:opacity-100" />
                          </button>
                        )
                      }

                      return (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 rounded-lg text-xs font-medium text-slate-700 border border-slate-200"
                        >
                          {srcType === 'document' ? (
                            <FileText className="w-3.5 h-3.5 text-blue-600 flex-shrink-0" />
                          ) : (
                            <Globe className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                          )}
                          <span>{srcName}</span>
                        </span>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <EmptyState
              icon={FlaskConical}
              title="No report selected"
              description="Start a new research question above or select a past task from your history."
            />
          )}
        </div>

        {/* History List */}
        <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-sm h-fit">
          <div className="flex items-center gap-2 mb-4">
            <Clock className="w-4 h-4 text-slate-500" />
            <h3 className="font-bold text-slate-900 text-base">Research History</h3>
          </div>

          <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-400 italic py-4">No past research runs recorded.</p>
            ) : (
              tasks.map((t) => {
                const isSelected = activeTask?.id === t.id
                return (
                  <div
                    key={t.id}
                    onClick={() => setActiveTask(t)}
                    className={`p-3.5 rounded-2xl border text-xs cursor-pointer transition-all ${
                      isSelected
                        ? 'border-blue-600 bg-blue-50/40 shadow-sm'
                        : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50/50'
                    }`}
                  >
                    <p className="font-semibold text-slate-800 line-clamp-2 mb-1">{t.question}</p>
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span>{new Date(t.created_at).toLocaleDateString()}</span>
                      <span
                        className={`px-2 py-0.5 rounded-full font-medium ${
                          t.status === 'complete'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}
                      >
                        {t.status}
                      </span>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>

      {/* Embedded PDF Viewer & Visual Provenance Modal (Lazily Loaded) */}
      <Suspense fallback={null}>
        {viewerState.isOpen && (
          <PDFViewerModal
            isOpen={viewerState.isOpen}
            onClose={handleClosePDFViewer}
            documentId={viewerState.documentId}
            documentTitle={viewerState.documentTitle}
            initialPage={viewerState.initialPage}
            passageText={viewerState.passageText}
            anchorPhrase={viewerState.anchorPhrase}
            claim={viewerState.claim}
            status={viewerState.status}
            confidence={viewerState.confidence}
          />
        )}
      </Suspense>
    </div>
  )
}
