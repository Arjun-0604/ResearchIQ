import React, { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  FileText,
  Search,
  Upload,
  GitCompare,
  Trash2,
  AlertCircle,
  X,
  CheckCircle2,
  Sparkles,
} from 'lucide-react'
import { documentService } from '../services/documents'
import { DocumentCard } from '../components/DocumentCard'
import { UploadBox } from '../components/UploadBox'
import { LoadingState } from '../components/LoadingState'
import { EmptyState } from '../components/EmptyState'
import { ConfirmModal } from '../components/ConfirmModal'
import { useToast } from '../components/Toast'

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
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    )
  }

  const handleCompare = async () => {
    if (selectedDocIds.length < 2) {
      toast.info('Please select at least 2 documents to compare.')
      return
    }
    try {
      setCompareModalOpen(true)
      setComparing(true)
      setComparisonResult(null)
      const res = await documentService.compare(selectedDocIds)
      setComparisonResult(res)
    } catch {
      toast.error('Failed to generate document comparison.')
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
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1 text-xs uppercase tracking-wider text-indigo-600">Research Problem</h4>
                    <p className="text-slate-700 leading-relaxed">{comparisonResult.research_problem || 'N/A'}</p>
                  </div>
                  <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                    <h4 className="font-semibold text-slate-900 mb-1 text-xs uppercase tracking-wider text-indigo-600">Methodology</h4>
                    <p className="text-slate-700 leading-relaxed">{comparisonResult.methodology || 'N/A'}</p>
                  </div>
                </div>

                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200">
                  <h4 className="font-semibold text-slate-900 mb-1 text-xs uppercase tracking-wider text-indigo-600">Approaches & Datasets</h4>
                  <p className="text-slate-700 leading-relaxed mb-2"><strong>Approach:</strong> {comparisonResult.approach || 'N/A'}</p>
                  <p className="text-slate-700 leading-relaxed"><strong>Datasets:</strong> {comparisonResult.datasets || 'N/A'}</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-emerald-50/50 border border-emerald-200">
                    <h4 className="font-semibold text-emerald-900 mb-1 text-xs uppercase tracking-wider">Key Similarities</h4>
                    <p className="text-slate-700 leading-relaxed">{comparisonResult.similarities || 'N/A'}</p>
                  </div>
                  <div className="p-4 rounded-2xl bg-amber-50/50 border border-amber-200">
                    <h4 className="font-semibold text-amber-900 mb-1 text-xs uppercase tracking-wider">Key Differences</h4>
                    <p className="text-slate-700 leading-relaxed">{comparisonResult.differences || 'N/A'}</p>
                  </div>
                </div>

                <div className="p-5 rounded-2xl bg-blue-50/60 border border-blue-200">
                  <h4 className="font-semibold text-blue-900 mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wider">
                    <Sparkles className="w-4 h-4 text-blue-600" />
                    <span>Key Takeaways</span>
                  </h4>
                  <p className="text-slate-800 font-medium leading-relaxed">{comparisonResult.key_takeaways || 'N/A'}</p>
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
    </div>
  )
}
