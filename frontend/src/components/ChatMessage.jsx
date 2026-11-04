import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Bot, User, CheckCircle2, AlertTriangle, ChevronDown, ChevronUp, ShieldCheck } from 'lucide-react'
import { SourceCard } from './SourceCard'

export const ChatMessage = ({ message }) => {
  const isAssistant = message.role === 'assistant'
  const [showClaims, setShowClaims] = useState(false)
  const verification = message.verification

  const cleanMarkdownContent = (text) => {
    if (!text) return ''
    return text
      .replace(/\\<br\s*\/?>/gi, '\n\n')
      .replace(/<br\s*\/?>/gi, '\n\n')
      .replace(/\\\*/g, '*')
  }

  return (
    <div className={`flex gap-3 my-4 ${isAssistant ? 'justify-start' : 'justify-end'}`}>
      {isAssistant && (
        <div className="w-8 h-8 rounded-xl bg-blue-600 text-white flex items-center justify-center flex-shrink-0 shadow-sm">
          <Bot className="w-4 h-4" />
        </div>
      )}

      <div
        className={`max-w-[85%] sm:max-w-[75%] rounded-2xl p-4 shadow-sm ${
          isAssistant
            ? 'bg-white border border-slate-200 text-slate-800'
            : 'bg-blue-600 text-white'
        }`}
      >
        <div className={`prose prose-sm max-w-none ${isAssistant ? 'prose-slate' : 'prose-invert'}`}>
          <ReactMarkdown
            components={{
              svg: () => null,
              h1: ({ node, ...props }) => <h1 className="text-base font-bold mt-3 mb-1.5 text-slate-900" {...props} />,
              h2: ({ node, ...props }) => <h2 className="text-sm font-bold mt-2.5 mb-1 text-slate-900" {...props} />,
              h3: ({ node, ...props }) => <h3 className="text-xs font-bold mt-2 mb-1 uppercase tracking-wider text-blue-600" {...props} />,
              p: ({ node, ...props }) => <p className="mb-2 leading-relaxed text-sm" {...props} />,
              ul: ({ node, ...props }) => <ul className="list-disc pl-5 mb-2 space-y-1 text-sm" {...props} />,
              ol: ({ node, ...props }) => <ol className="list-decimal pl-5 mb-2 space-y-1 text-sm" {...props} />,
              li: ({ node, ...props }) => <li className="leading-relaxed" {...props} />,
              strong: ({ node, ...props }) => <strong className="font-semibold text-slate-900" {...props} />,
              blockquote: ({ node, ...props }) => (
                <blockquote className="border-l-4 border-blue-500 pl-3 my-2 text-slate-600 italic bg-slate-50 py-1 rounded-r-lg" {...props} />
              ),
              code: ({ node, inline, ...props }) =>
                inline ? (
                  <code className="px-1.5 py-0.5 rounded bg-slate-100 text-blue-700 font-mono text-xs border border-slate-200" {...props} />
                ) : (
                  <code className="block p-3 rounded-xl bg-slate-900 text-slate-100 font-mono text-xs overflow-x-auto my-2" {...props} />
                ),
            }}
          >
            {cleanMarkdownContent(message.content)}
          </ReactMarkdown>
        </div>

        {/* Citation Verification & Evidence Quality Badge */}
        {isAssistant && verification && verification.total_claims > 0 && (
          <div className="mt-3 pt-2.5 border-t border-slate-100">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <ShieldCheck className={`w-4 h-4 ${verification.verified ? 'text-emerald-600' : 'text-amber-500'}`} />
                <span className="text-xs font-medium text-slate-700">
                  Citation Veracity: <strong className={verification.verified ? 'text-emerald-700' : 'text-amber-600'}>{verification.verification_score}%</strong>
                </span>
                <span className="text-[10px] text-slate-400">
                  ({verification.supported_claims}/{verification.total_claims} claims verified)
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowClaims(!showClaims)}
                aria-expanded={showClaims}
                aria-label={showClaims ? 'Hide verified claim details' : 'Audit verified claims details'}
                className="text-xs text-blue-600 hover:text-blue-700 font-medium flex items-center gap-0.5 focus:outline-none focus:underline"
              >
                {showClaims ? 'Hide details' : 'Audit claims'}
                {showClaims ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
            </div>

            {showClaims && verification.claims && (
              <div className="mt-2 space-y-1.5 bg-slate-50 p-2.5 rounded-xl border border-slate-200 text-xs">
                {verification.claims.map((claimObj, cIdx) => (
                  <div key={cIdx} className="flex items-start gap-1.5">
                    {claimObj.status === 'supported' ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 flex-shrink-0 mt-0.5" />
                    ) : (
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-500 flex-shrink-0 mt-0.5" />
                    )}
                    <div className="flex-1">
                      <p className="text-slate-800 leading-snug">"{claimObj.claim}"</p>
                      <p className="text-[10px] text-slate-500 mt-0.5">
                        <span className="font-semibold uppercase text-slate-600">{claimObj.status}</span> ({Math.round(claimObj.confidence * 100)}% match)
                        {claimObj.source_document && ` • ${claimObj.source_document} (p. ${Number(claimObj.source_page) === 0 ? 1 : claimObj.source_page})`}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {isAssistant && message.sources && message.sources.length > 0 && (
          <div className="mt-3 pt-2.5 border-t border-slate-100">
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
              Sources Referenced
            </p>
            <div className="flex flex-wrap gap-2">
              {message.sources.map((src, idx) => (
                <SourceCard key={idx} source={src} />
              ))}
            </div>
          </div>
        )}
      </div>

      {!isAssistant && (
        <div className="w-8 h-8 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center flex-shrink-0">
          <User className="w-4 h-4" />
        </div>
      )}
    </div>
  )
}
