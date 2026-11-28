import React, { useState, useEffect, useRef } from 'react'
import {
  X,
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  Maximize2,
  FileText,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Loader2,
  Quote,
  Sparkles,
} from 'lucide-react'
import * as pdfjsLib from 'pdfjs-dist'
import pdfWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { documentService } from '../services/documents'

// Configure PDF.js worker
if (typeof window !== 'undefined' && pdfjsLib.GlobalWorkerOptions) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorker
}

export const PDFViewerModal = ({
  isOpen,
  onClose,
  documentId,
  documentTitle,
  initialPage = 1,
  passageText = '',
  anchorPhrase = '',
  claim = '',
  status = 'supported',
  confidence = 100,
  citations = [],
}) => {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  const renderTaskRef = useRef(null)
  const modalRef = useRef(null)
  const previousActiveElementRef = useRef(null)

  const [pdfDoc, setPdfDoc] = useState(null)
  const [totalPages, setTotalPages] = useState(0)
  const [currentPage, setCurrentPage] = useState(initialPage || 1)
  const [pageInputValue, setPageInputValue] = useState(String(initialPage || 1))
  const [scale, setScale] = useState(1.25)
  const [loading, setLoading] = useState(true)
  const [rendering, setRendering] = useState(false)
  const [error, setError] = useState(null)
  const [highlightBoxes, setHighlightBoxes] = useState([])
  const [highlightFound, setHighlightFound] = useState(false)

  // Synchronize initial page on opening
  useEffect(() => {
    if (isOpen) {
      const p = initialPage > 0 ? initialPage : 1
      setCurrentPage(p)
      setPageInputValue(String(p))
      setError(null)
    }
  }, [isOpen, initialPage, documentId])

  // Sync page input display when currentPage changes
  useEffect(() => {
    setPageInputValue(String(currentPage))
  }, [currentPage])

  // Accessibility: Focus trap setup and active element restoration
  useEffect(() => {
    if (isOpen) {
      previousActiveElementRef.current = document.activeElement

      const timer = setTimeout(() => {
        if (modalRef.current) {
          const focusable = modalRef.current.querySelectorAll(
            'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
          if (focusable.length > 0) {
            focusable[0].focus()
          }
        }
      }, 50)

      return () => clearTimeout(timer)
    } else if (previousActiveElementRef.current && typeof previousActiveElementRef.current.focus === 'function') {
      previousActiveElementRef.current.focus()
    }
  }, [isOpen])

  // Fetch document arrayBuffer and load PDF.js document
  useEffect(() => {
    let isCancelled = false
    let loadedDoc = null

    if (!isOpen || !documentId) {
      setPdfDoc((prev) => {
        if (prev) {
          try {
            prev.destroy()
          } catch { }
        }
        return null
      })
      return
    }

    const loadDocument = async () => {
      try {
        setLoading(true)
        setError(null)

        const buffer = await documentService.getFileArrayBuffer(documentId)
        if (isCancelled) return

        const loadingTask = pdfjsLib.getDocument({
          data: new Uint8Array(buffer),
          cMapUrl: 'https://unpkg.com/pdfjs-dist@4.10.38/cmaps/',
          cMapPacked: true,
        })

        const doc = await loadingTask.promise
        if (isCancelled) {
          try {
            doc.destroy()
          } catch { }
          return
        }

        loadedDoc = doc
        setPdfDoc((prev) => {
          if (prev && prev !== doc) {
            try {
              prev.destroy()
            } catch { }
          }
          return doc
        })
        setTotalPages(doc.numPages)
        setLoading(false)
      } catch (err) {
        if (!isCancelled) {
          console.error('Failed to load PDF document:', err)
          setError(
            err.response?.status === 403
              ? 'Access denied. You do not have permission to view this document.'
              : err.response?.status === 404
                ? 'Document not found or has been removed.'
                : 'Failed to render PDF document. Please try again.'
          )
          setLoading(false)
        }
      }
    }

    loadDocument()

    return () => {
      isCancelled = true
      if (loadedDoc) {
        try {
          loadedDoc.destroy()
        } catch { }
      }
    }
  }, [isOpen, documentId])

  // Render active page on canvas and calculate text highlights
  useEffect(() => {
    let isCancelled = false

    if (!pdfDoc || !canvasRef.current || currentPage < 1 || currentPage > totalPages) {
      return
    }

    const renderPage = async () => {
      try {
        setRendering(true)

        // Cancel previous render if in progress
        if (renderTaskRef.current) {
          try {
            renderTaskRef.current.cancel()
          } catch {
            // ignore cancellation error
          }
        }

        const page = await pdfDoc.getPage(currentPage)
        if (isCancelled) return

        const viewport = page.getViewport({ scale })
        const canvas = canvasRef.current
        const context = canvas.getContext('2d')

        canvas.width = viewport.width
        canvas.height = viewport.height

        const renderContext = {
          canvasContext: context,
          viewport: viewport,
        }

        const task = page.render(renderContext)
        renderTaskRef.current = task

        await task.promise
        if (isCancelled) return

        // Compute visual text matching & highlights if passage text exists
        let boxes = []
        let found = false

        if (passageText || anchorPhrase) {
          try {
            const textContent = await page.getTextContent()
            const items = textContent.items || []

            // Normalize strings for matching
            const targetPhrase = (anchorPhrase || passageText).toLowerCase().replace(/\s+/g, ' ').trim()
            const targetTokens = targetPhrase.split(' ').filter((w) => w.length > 2)

            if (targetTokens.length > 0) {
              const matchedItems = []

              for (const item of items) {
                const itemStr = (item.str || '').toLowerCase()
                // Match if item contains any key token or significant overlap
                const matchesToken = targetTokens.some(
                  (token) => token.length > 3 && itemStr.includes(token)
                )

                if (matchesToken && item.transform) {
                  matchedItems.push(item)
                }
              }

              if (matchedItems.length > 0) {
                found = true
                boxes = matchedItems.map((item) => {
                  const [, , , scaleY, tx, ty] = item.transform
                  const [vx, vy] = viewport.convertToViewportPoint(tx, ty)
                  const width = item.width * scale
                  const height = (item.height || Math.abs(scaleY) || 12) * scale

                  return {
                    left: Math.max(0, vx),
                    top: Math.max(0, vy - height),
                    width: Math.max(12, width),
                    height: Math.max(14, height),
                  }
                })
              }
            }
          } catch (textErr) {
            console.warn('Text layer extraction warning:', textErr)
          }
        }

        setHighlightBoxes(boxes)
        setHighlightFound(found)
        setRendering(false)
      } catch (err) {
        if (!isCancelled && err?.name !== 'RenderingCancelledException') {
          console.error('Error rendering page:', err)
          setRendering(false)
        }
      }
    }

    renderPage()

    return () => {
      isCancelled = true
    }
  }, [pdfDoc, currentPage, scale, passageText, anchorPhrase, totalPages])

  // Handle keyboard navigation & focus trapping
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (!isOpen) return
      if (e.key === 'Escape') {
        onClose()
      } else if (e.key === 'ArrowLeft' && currentPage > 1) {
        setCurrentPage((prev) => prev - 1)
      } else if (e.key === 'ArrowRight' && currentPage < totalPages) {
        setCurrentPage((prev) => prev + 1)
      } else if (e.key === 'Tab' && modalRef.current) {
        const focusable = Array.from(
          modalRef.current.querySelectorAll(
            'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        )
        if (focusable.length === 0) return

        const firstElement = focusable[0]
        const lastElement = focusable[focusable.length - 1]

        if (e.shiftKey) {
          if (document.activeElement === firstElement) {
            e.preventDefault()
            lastElement.focus()
          }
        } else {
          if (document.activeElement === lastElement) {
            e.preventDefault()
            firstElement.focus()
          }
        }
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, currentPage, totalPages, onClose])

  if (!isOpen) return null

  const handlePrevPage = () => {
    if (currentPage > 1) setCurrentPage((p) => p - 1)
  }

  const handleNextPage = () => {
    if (currentPage < totalPages) setCurrentPage((p) => p + 1)
  }

  const handlePageJumpSubmit = () => {
    const parsed = parseInt(pageInputValue, 10)
    if (!isNaN(parsed) && parsed >= 1 && parsed <= (totalPages || 1)) {
      setCurrentPage(parsed)
    } else {
      setPageInputValue(String(currentPage))
    }
  }

  const handleZoomIn = () => {
    setScale((s) => Math.min(2.5, Math.round((s + 0.25) * 100) / 100))
  }

  const handleZoomOut = () => {
    setScale((s) => Math.max(0.75, Math.round((s - 0.25) * 100) / 100))
  }

  const handleResetZoom = () => {
    setScale(1.25)
  }

  const handleFitWidth = async () => {
    if (containerRef.current && pdfDoc && currentPage >= 1 && currentPage <= totalPages) {
      try {
        const page = await pdfDoc.getPage(currentPage)
        const unscaledViewport = page.getViewport({ scale: 1.0 })
        const containerWidth = containerRef.current.clientWidth - 64 // Account for padding
        if (unscaledViewport.width > 0 && containerWidth > 0) {
          const fitScale = Math.max(0.75, Math.min(2.5, Math.round((containerWidth / unscaledViewport.width) * 100) / 100))
          setScale(fitScale)
          return
        }
      } catch (err) {
        console.warn('Error calculating fit width:', err)
      }
    }
    setScale(1.25)
  }

  return (
    <div
      ref={modalRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby="pdf-viewer-title"
      tabIndex={-1}
      className="fixed inset-0 z-[60] flex items-center justify-center p-3 sm:p-6 bg-slate-900/80 backdrop-blur-sm animate-in fade-in duration-200 outline-none"
    >
      <div className="relative w-full max-w-7xl h-[94vh] bg-slate-900 rounded-3xl border border-slate-800 shadow-2xl flex flex-col overflow-hidden">
        {/* Top Control Bar */}
        <div className="h-16 px-6 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between gap-4 flex-shrink-0">
          {/* Document Title & Icon */}
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400">
              <FileText className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h3 id="pdf-viewer-title" className="text-sm font-semibold text-slate-100 truncate" title={documentTitle}>
                {documentTitle || 'Document Viewer'}
              </h3>
              <p className="text-[11px] text-slate-400 flex items-center gap-2">
                <span>Page {currentPage} of {totalPages || 1}</span>
                {highlightFound && (
                  <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                    <CheckCircle2 className="w-3 h-3" />
                    <span>Passage Highlighted</span>
                  </span>
                )}
              </p>
            </div>
          </div>

          {/* Page & Zoom Navigation Controls */}
          <div className="flex items-center gap-2">
            <div className="hidden sm:flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-xl p-1">
              <button
                type="button"
                onClick={handlePrevPage}
                disabled={currentPage <= 1 || loading}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 disabled:opacity-30 transition-colors"
                title="Previous Page (Left Arrow)"
                aria-label="Previous Page"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <div className="flex items-center gap-1 px-1 text-xs font-semibold text-slate-300">
                <input
                  type="number"
                  min={1}
                  max={totalPages || 1}
                  value={pageInputValue}
                  onChange={(e) => setPageInputValue(e.target.value)}
                  onBlur={handlePageJumpSubmit}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      handlePageJumpSubmit()
                    }
                  }}
                  aria-label="Jump to page"
                  className="w-12 text-center bg-slate-950 border border-slate-700 rounded px-1 py-0.5 text-xs text-slate-100 focus:outline-none focus:border-blue-500"
                />
                <span className="text-slate-400">/ {totalPages || 1}</span>
              </div>
              <button
                type="button"
                onClick={handleNextPage}
                disabled={currentPage >= totalPages || loading}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 disabled:opacity-30 transition-colors"
                title="Next Page (Right Arrow)"
                aria-label="Next Page"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-xl p-1">
              <button
                type="button"
                onClick={handleZoomOut}
                disabled={scale <= 0.75 || loading}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 disabled:opacity-30 transition-colors"
                title="Zoom Out"
                aria-label="Zoom Out"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleResetZoom}
                className="px-2 text-xs font-semibold text-slate-300 hover:text-white"
                title="Reset Zoom to 125%"
                aria-label="Reset Zoom"
              >
                {Math.round(scale * 100)}%
              </button>
              <button
                type="button"
                onClick={handleZoomIn}
                disabled={scale >= 2.5 || loading}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 disabled:opacity-30 transition-colors"
                title="Zoom In"
                aria-label="Zoom In"
              >
                <ZoomIn className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleFitWidth}
                disabled={loading}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 disabled:opacity-30 transition-colors"
                title="Fit to Width"
                aria-label="Fit to Width"
              >
                <Maximize2 className="w-4 h-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-slate-200 transition-colors"
              title="Close Viewer (Escape)"
              aria-label="Close Viewer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Body: Split View with Canvas & Provenance Inspector */}
        <div className="flex-1 flex flex-col lg:flex-row overflow-hidden bg-slate-950">
          {/* Main PDF Canvas Area */}
          <div
            ref={containerRef}
            className="flex-1 overflow-auto p-4 sm:p-8 flex items-start justify-center relative bg-slate-950/50"
          >
            {loading ? (
              <div className="m-auto flex flex-col items-center gap-3 text-slate-400">
                <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
                <p className="text-sm font-medium">Loading PDF document stream...</p>
              </div>
            ) : error ? (
              <div className="m-auto max-w-md p-6 rounded-2xl bg-slate-900 border border-rose-500/30 text-center space-y-3">
                <AlertCircle className="w-10 h-10 text-rose-400 mx-auto" />
                <h4 className="text-sm font-bold text-slate-100">Unable to Display Document</h4>
                <p className="text-xs text-slate-400">{error}</p>
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold transition-colors"
                >
                  Close Viewer
                </button>
              </div>
            ) : (
              <div className="relative inline-block shadow-2xl rounded-xl overflow-hidden border border-slate-800 bg-white">
                <canvas ref={canvasRef} className="block" />

                {/* Visual Highlights Overlay Layer */}
                {highlightBoxes.map((box, idx) => (
                  <div
                    key={idx}
                    style={{
                      position: 'absolute',
                      left: `${box.left}px`,
                      top: `${box.top}px`,
                      width: `${box.width}px`,
                      height: `${box.height}px`,
                    }}
                    className="bg-yellow-300/40 border border-yellow-500/70 rounded-sm pointer-events-none animate-pulse"
                  />
                ))}

                {rendering && (
                  <div className="absolute inset-0 bg-slate-950/20 backdrop-blur-[1px] flex items-center justify-center">
                    <Loader2 className="w-6 h-6 animate-spin text-blue-400" />
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Right Provenance Inspector Sidebar */}
          <div className="w-full lg:w-96 p-5 bg-slate-900/95 border-t lg:border-t-0 lg:border-l border-slate-800 flex flex-col overflow-y-auto space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-indigo-400" />
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                  Evidence Provenance
                </h4>
              </div>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${status === 'supported'
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                    : status === 'partially_supported'
                      ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                      : 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                  }`}
              >
                {status.replace('_', ' ')}
              </span>
            </div>

            {/* Answer Claim */}
            {claim && (
              <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 space-y-1.5">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-indigo-400">
                  Verified Research Claim
                </span>
                <p className="text-xs text-slate-200 leading-relaxed font-medium">{claim}</p>
              </div>
            )}

            {/* Passage Anchor Status */}
            <div
              className={`p-3 rounded-xl border text-xs flex items-start gap-2.5 ${highlightFound
                  ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
                  : 'bg-blue-500/10 border-blue-500/20 text-blue-300'
                }`}
            >
              {highlightFound ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="w-4 h-4 text-blue-400 flex-shrink-0 mt-0.5" />
              )}
              <div className="text-[11px] leading-relaxed">
                {highlightFound
                  ? `Cited passage anchored and highlighted on page ${currentPage}.`
                  : `Page ${currentPage} rendered. Text passage excerpt displayed below:`}
              </div>
            </div>

            {/* Supporting Passage Excerpt */}
            {passageText && (
              <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 space-y-1.5">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1">
                  <Quote className="w-3 h-3 text-slate-500" />
                  <span>Cited Source Passage</span>
                </span>
                <p className="text-xs text-slate-300 leading-relaxed italic bg-slate-900/60 p-2.5 rounded-lg border border-slate-800/80">
                  "{passageText}"
                </p>
              </div>
            )}

            {/* Citation Metadata Breakdown */}
            <div className="pt-2 border-t border-slate-800 space-y-2 text-[11px] text-slate-400">
              <div className="flex justify-between">
                <span>Confidence Fidelity:</span>
                <span className="font-semibold text-slate-200">
                  {typeof confidence === 'number' && confidence <= 1 ? Math.round(confidence * 100) : confidence}%
                </span>
              </div>
              <div className="flex justify-between">
                <span>Source Page:</span>
                <span className="font-semibold text-slate-200">Page {currentPage}</span>
              </div>
              <div className="flex justify-between">
                <span>Document:</span>
                <span className="font-semibold text-slate-200 truncate max-w-[180px]" title={documentTitle}>
                  {documentTitle}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

