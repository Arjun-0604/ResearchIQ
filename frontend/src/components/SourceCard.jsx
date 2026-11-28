import React from 'react'
import { FileText, ExternalLink } from 'lucide-react'

export const SourceCard = ({ source, onSelect }) => {
  if (!source) return null

  const isClickable = Boolean(source.document_id && typeof onSelect === 'function')
  const displayPage = source.page !== undefined
    ? (Number(source.page) === 0 ? 1 : source.page)
    : null
  const docTitle = source.document || source.source_name || 'Document'

  const handleClick = (e) => {
    if (isClickable) {
      e.preventDefault()
      onSelect(source)
    }
  }

  const handleKeyDown = (e) => {
    if (isClickable && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault()
      onSelect(source)
    }
  }

  const tooltipText = isClickable
    ? `Open ${docTitle}${displayPage ? ` (Page ${displayPage})` : ''} in PDF viewer`
    : docTitle

  return (
    <button
      type="button"
      onClick={handleClick}
      onKeyDown={handleKeyDown}
      disabled={!isClickable}
      title={tooltipText}
      aria-label={tooltipText}
      className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs text-left transition-all ${
        isClickable
          ? 'bg-slate-100 hover:bg-blue-50 border-slate-200 hover:border-blue-300 text-slate-700 hover:text-blue-700 cursor-pointer shadow-sm group focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1'
          : 'bg-slate-100 border-slate-200 text-slate-500 cursor-default opacity-85'
      }`}
    >
      <FileText className={`w-3.5 h-3.5 flex-shrink-0 transition-transform ${isClickable ? 'text-blue-600 group-hover:scale-110' : 'text-slate-400'}`} />
      <span className="font-medium truncate max-w-[200px]" title={docTitle}>
        {docTitle}
      </span>
      {displayPage !== null && (
        <span className="px-1.5 py-0.5 rounded bg-white font-mono text-[10px] text-slate-500 border border-slate-200 flex-shrink-0">
          p. {displayPage}
        </span>
      )}
      {isClickable && (
        <ExternalLink className="w-3 h-3 text-blue-500 opacity-60 group-hover:opacity-100 flex-shrink-0 transition-opacity" />
      )}
    </button>
  )
}
