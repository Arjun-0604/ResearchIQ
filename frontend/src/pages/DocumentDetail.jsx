import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  FileText,
  ArrowLeft,
  Clock,
  HardDrive,
  BookOpen,
  Sparkles,
  Loader2,
  Trash2,
  CheckCircle2,
  ListChecks,
} from 'lucide-react'
import { documentService } from '../services/documents'
import { LoadingState } from '../components/LoadingState'
import { ConfirmModal } from '../components/ConfirmModal'
import { useToast } from '../components/Toast'

export const DocumentDetail = () => {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()

  const [document, setDocument] = useState(null)
  const [loading, setLoading] = useState(true)
  const [summarizing, setSummarizing] = useState(false)
  const [showDeleteModal, setShowDeleteModal] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const fetchDoc = async () => {
    try {
      const data = await documentService.get(id)
      setDocument(data)
    } catch {
      toast.error('Failed to load document details.')
      navigate('/documents')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDoc()
  }, [id])

  const handleSummarize = async () => {
    try {
      setSummarizing(true)
      const res = await documentService.summarize(id)
      toast.success('Hierarchical summary generated!')
      setDocument((prev) => ({ ...prev, summary: res }))
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to summarize document.'
      toast.error(msg)
    } finally {
      setSummarizing(false)
    }
  }

  const handleDelete = () => {
    setShowDeleteModal(true)
  }

  const confirmDelete = async () => {
    try {
      setDeleting(true)
      await documentService.remove(id)
      toast.success('Document deleted.')
      navigate('/documents')
    } catch {
      toast.error('Failed to delete document.')
    } finally {
      setDeleting(false)
      setShowDeleteModal(false)
    }
  }

  if (loading) {
    return <LoadingState message="Loading document details..." />
  }

  if (!document) return null

  const summary = document.summary || {}
  const shortSummary = summary.short_summary || ''
  const detailed = summary.detailed_summary || {}

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* Back button and Header */}
      <div className="flex items-center justify-between">
        <button
          onClick={() => navigate('/documents')}
          className="inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Documents</span>
        </button>

        <button
          onClick={handleDelete}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-semibold text-rose-600 hover:bg-rose-50 transition-colors border border-rose-200"
        >
          <Trash2 className="w-4 h-4" />
          <span>Delete Document</span>
        </button>
      </div>

      {/* Main Document Card */}
      <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center flex-shrink-0 shadow-sm">
            <FileText className="w-7 h-7" />
          </div>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900 leading-snug">
              {document.original_filename}
            </h1>
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 mt-2">
              <span className="flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                {new Date(document.created_at).toLocaleDateString()}
              </span>
              <span>•</span>
              <span className="flex items-center gap-1.5">
                <HardDrive className="w-3.5 h-3.5" />
                {(document.file_size / (1024 * 1024)).toFixed(2)} MB
              </span>
              <span>•</span>
              <span className="flex items-center gap-1.5">
                <BookOpen className="w-3.5 h-3.5" />
                {document.page_count ? `${document.page_count} Pages` : 'Indexed'}
              </span>
              <span>•</span>
              <span className="px-2.5 py-0.5 rounded-full font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
                {document.status}
              </span>
            </div>
          </div>
        </div>

        <button
          onClick={handleSummarize}
          disabled={summarizing || document.status !== 'ready'}
          title={document.status !== 'ready' ? 'Document must be in ready status to summarize' : ''}
          className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-md shadow-blue-600/20 disabled:opacity-50 transition-all flex-shrink-0"
        >
          {summarizing ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Generating Map-Reduce Summary...</span>
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>{document.summary ? 'Regenerate Summary' : 'Generate Summary'}</span>
            </>
          )}
        </button>
      </div>

      {/* Summary Content */}
      {document.summary ? (
        <div className="space-y-6">
          {/* Short Summary Highlights */}
          {shortSummary && (
            <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm">
              <div className="flex items-center gap-2 mb-4">
                <ListChecks className="w-5 h-5 text-blue-600" />
                <h2 className="text-lg font-bold text-slate-900">Executive Bullet Summary</h2>
              </div>
              <div className="p-4 bg-slate-50 rounded-2xl border border-slate-100 text-slate-700 text-sm whitespace-pre-line leading-relaxed">
                {shortSummary}
              </div>
            </div>
          )}

          {/* Detailed Structural Breakdown */}
          {detailed && Object.keys(detailed).length > 0 && (
            <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
              <div className="flex items-center gap-2 pb-4 border-b border-slate-100">
                <Sparkles className="w-5 h-5 text-indigo-600" />
                <h2 className="text-lg font-bold text-slate-900">Detailed Structured Breakdown</h2>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
                {detailed.abstract && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Abstract Overview</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.abstract}</p>
                  </div>
                )}
                {detailed.problem && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Problem Statement</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.problem}</p>
                  </div>
                )}
                {detailed.methodology && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Methodology & Architecture</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.methodology}</p>
                  </div>
                )}
                {detailed.key_findings && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Key Findings</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.key_findings}</p>
                  </div>
                )}
                {detailed.results && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Results & Performance</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.results}</p>
                  </div>
                )}
                {detailed.limitations && (
                  <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200">
                    <h3 className="font-semibold text-xs text-indigo-600 uppercase tracking-wider mb-1">Limitations & Scope</h3>
                    <p className="text-slate-700 leading-relaxed">{detailed.limitations}</p>
                  </div>
                )}
              </div>

              {detailed.conclusion && (
                <div className="p-5 rounded-2xl bg-blue-50/50 border border-blue-200 text-sm">
                  <h3 className="font-semibold text-xs text-blue-800 uppercase tracking-wider mb-1">Conclusion</h3>
                  <p className="text-slate-800 leading-relaxed">{detailed.conclusion}</p>
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="bg-white p-12 rounded-3xl border border-slate-200 text-center">
          <Sparkles className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-slate-800 mb-1">No summary generated yet</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto mb-6">
            Click the button above to extract structured bullet points and an in-depth breakdown of this paper.
          </p>
          <button
            onClick={handleSummarize}
            disabled={summarizing}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 transition-all"
          >
            <Sparkles className="w-4 h-4" />
            <span>Generate Document Summary</span>
          </button>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={showDeleteModal}
        title="Delete Document"
        message={`Are you sure you want to delete "${document.original_filename}"? All associated summaries, vector embeddings, and chunks will be permanently removed.`}
        confirmText="Delete Document"
        cancelText="Cancel"
        variant="danger"
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => !deleting && setShowDeleteModal(false)}
      />
    </div>
  )
}
