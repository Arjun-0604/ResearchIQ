import React, { useState, useEffect, useRef, lazy, Suspense } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  FileText,
  Search,
  Upload,
  GitCompare,
  Trash2,
  AlertCircle,
  AlertTriangle,
  X,
  CheckCircle2,
  Sparkles,
  ShieldCheck,
  ExternalLink,
  HelpCircle,
} from 'lucide-react'
import { documentService } from '../services/documents'
import { DocumentCard } from '../components/DocumentCard'
import { UploadBox } from '../components/UploadBox'
import { LoadingState } from '../components/LoadingState'
import { EmptyState } from '../components/EmptyState'
import { ConfirmModal } from '../components/ConfirmModal'
import { useToast } from '../components/Toast'

const PDFViewerModal = lazy(() =>
  import('../components/PDFViewerModal').then((m) => ({
    default: m.PDFViewerModal,
  }))
)

export const Documents = () => {
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [uploading, setUploading] = useState(false)
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [selectedDocIds, setSelectedDocIds] = useState([])

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  // Polling ref to prevent timer leaks on unmount
  const pollersRef = useRef(new Set())

  // Comparison modal state
  const [compareModalOpen, setCompareModalOpen] = useState(false)
  const [comparing, setComparing] = useState(false)
  const [comparisonResult, setComparisonResult] = useState(null)

  // PDF Viewer modal state for citation provenance deep-linking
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

  const handleOpenPDFViewer = (citation, claimText = '') => {
    setViewerState({
      isOpen: true,
      documentId: citation.document_id,
      documentTitle: citation.document_name || citation.document || 'Document',
      initialPage: Number(citation.page) || 1,
      passageText: citation.passage_text || citation.evidence_excerpt || '',
      anchorPhrase: citation.anchor_phrase || '',
      claim: claimText,
      status: citation.status || 'supported',
      confidence: Math.round((citation.confidence || 1.0) * 100),
    })
  }

  const handleClosePDFViewer = () => {
    setViewerState((prev) => ({ ...prev, isOpen: false }))
  }

  const renderClaimList = (items, structuredItems, emptyMessage) => {
    const claims = structuredItems && structuredItems.length > 0 ? structuredItems : null

    if (claims && claims.length > 0) {
      return (
        <div className="space-y-3">
          {claims.map((claim, idx) => {
            const status = claim.verification_status || 'supported'
            const numStatus = claim.numerical_status || 'not_applicable'
            const citations = claim.citations || []

            return (
              <div
                key={idx}
                className="p-3.5 rounded-xl bg-white/90 border border-slate-200/80 shadow-xs space-y-2 transition-all hover:border-slate-300"
                data-testid="comparison-claim-item"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-slate-800 leading-relaxed font-medium text-sm flex-1">
                    {claim.text}
                  </p>
                  <div className="flex items-center gap-1.5 flex-shrink-0">
                    {status === 'supported' && (
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
                        title="Directly verified by retrieved document excerpts"
                        data-testid="claim-status-supported"
                      >
                        <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                        <span>Supported</span>
                      </span>
                    )}
                    {status === 'partially_supported' && (
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200"
                        title="Partially corroborated by source evidence"
                        data-testid="claim-status-partial"
                      >
                        <AlertTriangle className="w-3 h-3 text-amber-600" />
                        <span>Partial</span>
                      </span>
                    )}
                    {status === 'unsupported' && (
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200"
                        title="Evaluated against source excerpts, but no corroborating evidence found"
                        data-testid="claim-status-unsupported"
                      >
                        <AlertCircle className="w-3 h-3 text-rose-600" />
                        <span>Unsupported</span>
                      </span>
                    )}
                    {(status === 'unverified' || status === 'verification_failed') && (
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-300"
                        title={claim.explanation || "Evidence verification could not be completed for this claim"}
                        data-testid="claim-status-unverified"
                      >
                        <HelpCircle className="w-3 h-3 text-slate-500" />
                        <span>Unverified</span>
                      </span>
                    )}
                    {numStatus === 'verified' && (
                      <span
                        className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-blue-50 text-blue-700 border border-blue-200 uppercase tracking-tight"
                        data-testid="claim-metric-verified"
                      >
                        Metrics Verified
                      </span>
                    )}
                    {numStatus === 'unverified' && (
                      <span
                        className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 uppercase tracking-tight"
                        data-testid="claim-metric-unverified"
                      >
                        Unverified Metric
                      </span>
                    )}
                  </div>
                </div>

                {citations.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-100">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mr-1">
                      Sources:
                    </span>
                    {citations.map((cit, cIdx) => (
                      <button
                        key={cIdx}
                        type="button"
                        onClick={() => handleOpenPDFViewer(cit, claim.text)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-50/80 hover:bg-indigo-100 text-indigo-700 hover:text-indigo-900 border border-indigo-200/60 hover:border-indigo-300 text-xs font-medium transition-all shadow-xs cursor-pointer group"
                        title={`Click to inspect deep-linked page ${cit.page} in ${cit.document_name}`}
                        data-testid="comparison-citation-chip"
                      >
                        <FileText className="w-3 h-3 text-indigo-500 group-hover:text-indigo-700 flex-shrink-0" />
                        <span className="max-w-[160px] truncate">{cit.document_name}</span>
                        <span className="font-semibold text-indigo-600">p. {cit.page}</span>
                        <ExternalLink className="w-2.5 h-2.5 opacity-60 group-hover:opacity-100" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )
    }

    if (Array.isArray(items) && items.length > 0) {
      return (
        <ul className="space-y-1.5 list-disc list-inside text-slate-700 leading-relaxed">
          {items.map((item, idx) => (
            <li key={idx}>{item}</li>
          ))}
        </ul>
      )
    }
    if (typeof items === 'string' && items.trim()) {
      return <p className="text-slate-700 leading-relaxed">{items}</p>
    }
    return <p className="text-slate-400 italic text-xs">{emptyMessage}</p>
  }

  const navigate = useNavigate()
  const toast = useToast()

  const fetchDocuments = async (searchQuery = '') => {
    try {
      const data = await documentService.list(searchQuery)
      setDocuments(data)
    } catch {
      toast.error('Failed to load documents.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDocuments()
    return () => {
      // Clean up all background polling timers on unmount
      pollersRef.current.forEach((timerId) => clearInterval(timerId))
      pollersRef.current.clear()
    }
  }, [])

  const handleSearch = (e) => {
    e.preventDefault()
    fetchDocuments(search)
  }

  const handleUpload = async (file) => {
    try {
      setUploading(true)
      const doc = await documentService.upload(file)
      toast.success('Document uploaded! Processing in background.')
      setShowUploadModal(false)
      fetchDocuments()

      // Poll periodically with safety counter and cleanup
      let attempts = 0
      const maxAttempts = 40
      const interval = setInterval(async () => {
        attempts += 1
        try {
          const updated = await documentService.get(doc.id)
          if (updated.status === 'ready' || updated.status === 'failed' || attempts >= maxAttempts) {
            clearInterval(interval)
            pollersRef.current.delete(interval)
            fetchDocuments()
          }
        } catch {
          clearInterval(interval)
          pollersRef.current.delete(interval)
        }
      }, 3000)
      pollersRef.current.add(interval)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to upload document.')
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = (id) => {
    const doc = documents.find((d) => d.id === id)
    setDeleteTarget(doc || { id, original_filename: 'Document' })
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      setDeleting(true)
      await documentService.remove(deleteTarget.id)
      toast.success('Document deleted.')
      setDocuments((prev) => prev.filter((d) => d.id !== deleteTarget.id))
      setSelectedDocIds((prev) => prev.filter((docId) => docId !== deleteTarget.id))
      setDeleteTarget(null)
    } catch {
      toast.error('Failed to delete document.')
    } finally {
      setDeleting(false)
    }
  }

  const toggleSelect = (id) => {
    setSelectedDocIds((prev) => {
      if (prev.includes(id)) {
        return prev.filter((item) => item !== id)
      }
      if (prev.length >= 5) {
        toast.info('You can compare a maximum of 5 documents at a time.')
        return prev
      }
      return [...prev, id]
    })
  }

  const handleCompare = async () => {
    if (selectedDocIds.length < 2) {
      toast.info('Please select at least 2 documents to compare.')
      return
    }
    if (selectedDocIds.length > 5) {
      toast.info('You can compare a maximum of 5 documents at a time.')
      return
    }
    try {
      setCompareModalOpen(true)
      setComparing(true)
      setComparisonResult(null)
      const res = await documentService.compare(selectedDocIds)
      setComparisonResult(res)
    } catch (err) {
      const detail = err.response?.data?.detail
      const msg = typeof detail === 'string' ? detail : 'Failed to generate document comparison.'
      toast.error(msg)
      setCompareModalOpen(false)
    } finally {
      setComparing(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Documents</h1>
          <p className="text-sm text-slate-500">
            Manage, summarize, and cross-compare your indexed PDF literature.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {selectedDocIds.length >= 2 && (
            <button
              onClick={handleCompare}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold shadow-md shadow-indigo-600/20 transition-all"
            >
              <GitCompare className="w-4 h-4" />
              <span>Compare Selected ({selectedDocIds.length})</span>
            </button>
          )}

          <button
            onClick={() => setShowUploadModal(true)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-md shadow-blue-600/20 transition-all"
          >
            <Upload className="w-4 h-4" />
            <span>Upload PDF</span>
          </button>
        </div>
      </div>

      {/* Search Bar */}
      <form onSubmit={handleSearch} className="flex gap-3">
        <div className="relative flex-1">
          <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
            <Search className="w-4 h-4" />
          </div>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search documents by filename..."
            className="w-full pl-10 pr-4 py-2.5 bg-white border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all shadow-sm"
          />
        </div>
        <button
          type="submit"
          className="px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold rounded-xl transition-all"
        >
          Search
        </button>
      </form>

      {/* Document Grid */}
      {loading ? (
        <LoadingState message="Fetching your documents..." />
      ) : documents.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents found"
          description={search ? "No documents matched your search query." : "Upload your first research paper to get started."}
          action={
            <button
              onClick={() => setShowUploadModal(true)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-all"
            >
              <Upload className="w-4 h-4" />
              <span>Upload Document</span>
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {documents.map((doc) => (
            <DocumentCard
              key={doc.id}
              document={doc}
              selected={selectedDocIds.includes(doc.id)}
              onSelect={toggleSelect}
              onDelete={handleDelete}
              onClick={() => navigate(`/documents/${doc.id}`)}
            />
          ))}
        </div>
      )}

      {/* Upload Modal */}
      {showUploadModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="upload-modal-title"
        >
          <div className="bg-white rounded-3xl p-6 sm:p-8 max-w-lg w-full shadow-2xl relative">
            <div className="flex items-center justify-between mb-6">
              <h3 id="upload-modal-title" className="text-lg font-bold text-slate-900">Upload Research Document</h3>
              <button
                type="button"
                onClick={() => setShowUploadModal(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
                aria-label="Close upload dialog"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <UploadBox onUpload={handleUpload} loading={uploading} />
          </div>
        </div>
      )}

      {/* Comparison Modal */}
      {compareModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="compare-modal-title"
        >
          <div className="bg-white rounded-3xl p-6 sm:p-8 max-w-4xl w-full max-h-[90vh] overflow-y-auto shadow-2xl relative">
            <div className="flex items-center justify-between pb-4 mb-6 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <GitCompare className="w-5 h-5 text-indigo-600" />
                <h3 id="compare-modal-title" className="text-lg font-bold text-slate-900">Multi-Document Comparison</h3>
              </div>
              <button
                type="button"
                onClick={() => setCompareModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                aria-label="Close comparison dialog"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {comparing ? (
              <LoadingState message="Synthesizing cross-paper analysis & comparison..." />
            ) : comparisonResult ? (
              <div className="space-y-6 text-sm">
                {/* Compared Documents Badges */}
                {(() => {
                  const comparedDocs = comparisonResult?.documents?.length
                    ? comparisonResult.documents
                    : documents.filter((d) => selectedDocIds.includes(d.id))
                  if (!comparedDocs.length) return null
                  return (
                    <div className="flex flex-wrap items-center gap-2 pb-4 border-b border-slate-100">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Comparing ({comparedDocs.length}):
                      </span>
                      {comparedDocs.map((doc, idx) => (
                        <span
                          key={doc.id || idx}
                          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-xl bg-indigo-50 border border-indigo-100 text-indigo-700 text-xs font-medium max-w-[260px] truncate shadow-sm"
                          title={doc.filename || doc.original_filename || doc.id}
                        >
                          <FileText className="w-3.5 h-3.5 flex-shrink-0 text-indigo-500" />
                          <span className="truncate">{doc.filename || doc.original_filename || `Document ${idx + 1}`}</span>
                        </span>
                      ))}
                    </div>
                  )
                })()}

                {/* Verification Grounding Summary Banner */}
                {comparisonResult.verification && (
                  <div
                    className="p-4 rounded-2xl bg-gradient-to-r from-indigo-50/70 via-blue-50/50 to-purple-50/70 border border-indigo-100/80 shadow-xs"
                    data-testid="comparison-verification-banner"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <div className="p-2 rounded-xl bg-indigo-600 text-white shadow-xs shadow-indigo-600/20">
                          <ShieldCheck className="w-5 h-5" />
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-slate-900 text-sm">Evidence Grounding & Citation Audit</span>
                            {comparisonResult.verification.total_claims === 0 ? (
                              <span
                                className="px-2 py-0.5 rounded-full text-xs font-bold border bg-slate-100 text-slate-600 border-slate-300"
                                data-testid="grounding-score-badge"
                              >
                                No claims to verify
                              </span>
                            ) : comparisonResult.verification.grounding_score === null || comparisonResult.verification.grounding_score === undefined ? (
                              <span
                                className="px-2 py-0.5 rounded-full text-xs font-bold border bg-slate-100 text-slate-600 border-slate-300"
                                data-testid="grounding-score-badge"
                              >
                                Verification Unavailable
                              </span>
                            ) : (
                              <span
                                className={`px-2 py-0.5 rounded-full text-xs font-bold border ${
                                  comparisonResult.verification.grounding_score >= 80
                                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                    : comparisonResult.verification.grounding_score >= 50
                                    ? 'bg-amber-50 text-amber-700 border-amber-200'
                                    : 'bg-rose-50 text-rose-700 border-rose-200'
                                }`}
                                data-testid="grounding-score-badge"
                              >
                                {comparisonResult.verification.grounding_score}% Grounded
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-slate-500 mt-0.5">
                            {comparisonResult.verification.total_claims === 0
                              ? 'No comparative claims were synthesized from the selected documents.'
                              : comparisonResult.verification.grounding_score === null || comparisonResult.verification.grounding_score === undefined
                              ? 'Evidence verification could not be completed for these claims.'
                              : 'Cross-document synthesis verified against retrieved PDF source chunks with character offsets.'}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 text-xs font-medium">
                        {comparisonResult.verification.total_claims === 0 ? (
                          <span className="text-xs text-slate-500 italic">No claims available for verification</span>
                        ) : (
                          <>
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-100/80 text-emerald-800 border border-emerald-200">
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                              <span>{comparisonResult.verification.supported_claims || 0} Supported</span>
                            </span>
                            {comparisonResult.verification.partially_supported_claims > 0 && (
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-100/80 text-amber-800 border border-amber-200">
                                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                                <span>{comparisonResult.verification.partially_supported_claims} Partial</span>
                              </span>
                            )}
                            {comparisonResult.verification.unsupported_claims > 0 && (
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-100/80 text-rose-800 border border-rose-200">
                                <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
                                <span>{comparisonResult.verification.unsupported_claims} Unsupported</span>
                              </span>
                            )}
                            {(comparisonResult.verification.unverified_claims || 0) > 0 && (
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 border border-slate-300">
                                <HelpCircle className="w-3.5 h-3.5 text-slate-500" />
                                <span>{comparisonResult.verification.unverified_claims} Unverified</span>
                              </span>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                )}

                {/* Overview */}
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                  <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                    Executive Overview
                  </h4>
                  <p className="text-slate-700 leading-relaxed">
                    {comparisonResult.overview || 'Information not provided in source excerpts.'}
                  </p>
                </div>

                {/* Research Problem & Methodology Comparison */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                      Research Problem
                    </h4>
                    <p className="text-slate-700 leading-relaxed">
                      {comparisonResult.research_problem || 'Information not provided in source excerpts.'}
                    </p>
                  </div>
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                      Methodology Comparison
                    </h4>
                    <p className="text-slate-700 leading-relaxed">
                      {comparisonResult.methodology_comparison || comparisonResult.methodology || 'Information not provided in source excerpts.'}
                    </p>
                  </div>
                </div>

                {/* Approach & Datasets */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                      Architectural Approach
                    </h4>
                    <p className="text-slate-700 leading-relaxed">
                      {comparisonResult.approach || 'Information not provided in source excerpts.'}
                    </p>
                  </div>
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                      Datasets & Benchmarks
                    </h4>
                    <p className="text-slate-700 leading-relaxed">
                      {comparisonResult.datasets || 'Information not provided in source excerpts.'}
                    </p>
                  </div>
                </div>

                {/* Results & Metrics Comparison */}
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                  <h4 className="font-semibold text-slate-900 mb-1.5 text-xs uppercase tracking-wider text-indigo-600">
                    Results & Metrics Comparison
                  </h4>
                  <p className="text-slate-700 leading-relaxed">
                    {comparisonResult.results_comparison || 'Information not provided in source excerpts.'}
                  </p>
                </div>

                {/* Key Similarities & Key Differences */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-emerald-50/50 border border-emerald-200">
                    <h4 className="font-semibold text-emerald-900 mb-2 text-xs uppercase tracking-wider">
                      Key Similarities
                    </h4>
                    {renderClaimList(
                      comparisonResult.similarities,
                      comparisonResult.structured_similarities,
                      'No specific similarities identified in source excerpts.'
                    )}
                  </div>
                  <div className="p-4 rounded-2xl bg-amber-50/50 border border-amber-200">
                    <h4 className="font-semibold text-amber-900 mb-2 text-xs uppercase tracking-wider">
                      Key Differences
                    </h4>
                    {renderClaimList(
                      comparisonResult.differences,
                      comparisonResult.structured_differences,
                      'No specific differences identified in source excerpts.'
                    )}
                  </div>
                </div>

                {/* Contradictions & Conflicts */}
                <div className="p-4 rounded-2xl bg-rose-50/50 border border-rose-200">
                  <h4 className="font-semibold text-rose-900 mb-2 text-xs uppercase tracking-wider">
                    Contradictions & Conflicting Findings
                  </h4>
                  {renderClaimList(
                    comparisonResult.contradictions_or_conflicts,
                    comparisonResult.structured_contradictions,
                    'No opposing or contradictory findings identified across papers.'
                  )}
                </div>

                {/* Key Takeaways */}
                <div className="p-5 rounded-2xl bg-blue-50/60 border border-blue-200">
                  <h4 className="font-semibold text-blue-900 mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wider">
                    <Sparkles className="w-4 h-4 text-blue-600" />
                    <span>Key Takeaways</span>
                  </h4>
                  <p className="text-slate-800 font-medium leading-relaxed">
                    {comparisonResult.key_takeaways || 'Information not provided in source excerpts.'}
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-slate-500 text-center py-8">No comparison data returned.</p>
            )}
          </div>
        </div>
      )}
      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={Boolean(deleteTarget)}
        title="Delete Document"
        message={`Are you sure you want to delete "${deleteTarget?.original_filename || 'this document'}"? All indexed vector embeddings and chunks will be permanently removed.`}
        confirmText="Delete Document"
        cancelText="Cancel"
        variant="danger"
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => !deleting && setDeleteTarget(null)}
      />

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
