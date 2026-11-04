import React from 'react'
import { FileText, Tag } from 'lucide-react'

export const SourceCard = ({ source }) => {
  if (!source) return null

  return (
    <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-700 hover:bg-slate-200 transition-colors">
      <FileText className="w-3.5 h-3.5 text-blue-600 flex-shrink-0" />
      <span className="font-medium truncate max-w-[200px]" title={source.document}>
        {source.document || 'Document'}
      </span>
      {source.page !== undefined && (
        <span className="px-1.5 py-0.5 rounded bg-white font-mono text-[10px] text-slate-500 border border-slate-200">
          p. {Number(source.page) === 0 ? 1 : source.page}
        </span>
      )}
    </div>
  )
}
