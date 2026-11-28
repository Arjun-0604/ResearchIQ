import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Bot, User, CheckCircle2, AlertTriangle, ChevronDown, ChevronUp, ShieldCheck } from 'lucide-react'
import { SourceCard } from './SourceCard'

export const ChatMessage = ({ message, onSelectCitation }) => {
  const isAssistant = message.role === 'assistant'
  const [showClaims, setShowClaims] = useState(false)
  const verification = message.verification

  const matchSourceIndex = (docName, pageNum) => {
    if (!message.sources || !Array.isArray(message.sources) || message.sources.length === 0) {
      return -1
    }
    const cleanDoc = (docName || '').replace(/^Doc:\s*/i, '').trim().toLowerCase()
    const targetPage = parseInt(pageNum, 10)

    // Tier 1: Case-insensitive exact filename match and matching page
    const exactMatches = []
    message.sources.forEach((src, idx) => {
      const srcDoc = (src.document || src.source_name || '').trim().toLowerCase()
      const srcPage = Number(src.page) === 0 ? 1 : Number(src.page)
      if (srcDoc === cleanDoc && srcPage === targetPage && src.document_id) {
        exactMatches.push(idx)
      }
    })
    if (exactMatches.length === 1) return exactMatches[0]

    // Tier 2: Substring match only if exactly one source matches unambiguously
    const subMatches = []
    message.sources.forEach((src, idx) => {
      const srcDoc = (src.document || src.source_name || '').trim().toLowerCase()
      const srcPage = Number(src.page) === 0 ? 1 : Number(src.page)
      if (srcPage === targetPage && src.document_id) {
        if (srcDoc.includes(cleanDoc) || cleanDoc.includes(srcDoc)) {
          subMatches.push(idx)
        }
      }
    })
    if (subMatches.length === 1) return subMatches[0]

    // Fallback: Ambiguous or no match found
    return -1
  }

  const cleanMarkdownContent = (text) => {
    if (!text) return ''
    let cleaned = text
      .replace(/\\<br\s*\/?>/gi, '\n\n')
      .replace(/<br\s*\/?>/gi, '\n\n')
      .replace(/\\\*/g, '*')

    // Parse inline citations outside of code blocks: [Doc: name, Page: X] or [name — Page X]
    if (isAssistant && message.sources && message.sources.length > 0) {
      const codeFenceSplit = cleaned.split(/(```[\s\S]*?```)/g)
      cleaned = codeFenceSplit
        .map((segment) => {
          if (segment.startsWith('```')) {
            return segment
          }
          return segment.replace(
            /\[(?:Doc:\s*)?([^,\]\n]+?)(?:,\s*|\s*[-—–]\s*)(?:Page\s*:?|p\.)\s*(\d+)\]/gi,
            (match, docName, pageNum) => {
              const matchedIdx = matchSourceIndex(docName, pageNum)
              if (matchedIdx >= 0) {
                return `[${match}](#citation-source-${matchedIdx})`
              }
              return match
            }
          )
        })
        .join('')
    }

    return cleaned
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
              a: ({ node, href, children, ...props }) => {
                if (href && href.startsWith('#citation-source-')) {
                  const idx = parseInt(href.replace('#citation-source-', ''), 10)
                  const src = message.sources && message.sources[idx]
                  if (src && src.document_id && typeof onSelectCitation === 'function') {
                    return (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.preventDefault()
                          onSelectCitation({
                            documentId: src.document_id,
                            documentTitle: src.document || src.source_name || 'Document',
                            page: Number(src.page) === 0 ? 1 : (Number(src.page) || 1),
                            passageText: src.passage_text || src.content || '',
                            anchorPhrase: src.anchor_phrase || '',
                            status: 'supported',
                            confidence: src.relevance_score !== undefined ? src.relevance_score : 100,
                          })
                        }}
                        title={`Open ${src.document || 'Document'} (Page ${Number(src.page) === 0 ? 1 : (Number(src.page) || 1)}) in PDF viewer`}
                        className="inline-flex items-center gap-0.5 px-1.5 py-0.5 mx-0.5 rounded bg-blue-50 hover:bg-blue-100 text-blue-700 font-medium text-xs border border-blue-200 transition-colors cursor-pointer align-baseline focus:outline-none focus:ring-1 focus:ring-blue-500"
                      >
                        <span>{children}</span>
                      </button>
                    )
                  }
                  return (
                    <span className="inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded bg-slate-100 text-slate-600 text-xs border border-slate-200">
                      {children}
                    </span>
                  )
                }
                return (
                  <a href={href} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline" {...props}>
                    {children}
                  </a>
                )
              },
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
                      <div className="flex flex-wrap items-center gap-2 mt-1">
                        <span className="text-[10px] text-slate-500">
                          <span className="font-semibold uppercase text-slate-600">{claimObj.status}</span> ({Math.round(claimObj.confidence <= 1 ? claimObj.confidence * 100 : claimObj.confidence)}% match)
                          {claimObj.source_document && ` • ${claimObj.source_document} (p. ${Number(claimObj.source_page) === 0 ? 1 : claimObj.source_page})`}
                        </span>
                        {claimObj.document_id && typeof onSelectCitation === 'function' && (
                          <button
                            type="button"
                            onClick={() =>
                              onSelectCitation({
                                documentId: claimObj.document_id,
                                documentTitle: claimObj.source_document || 'Document',
                                page: Number(claimObj.source_page) === 0 ? 1 : (Number(claimObj.source_page) || 1),
                                passageText: claimObj.passage_text || claimObj.source_excerpt || '',
                                anchorPhrase: claimObj.anchor_phrase || '',
                                claim: claimObj.claim || '',
                                status: claimObj.status || 'supported',
                                confidence: claimObj.confidence !== undefined ? claimObj.confidence : 100,
                              })
                            }
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:text-blue-700 hover:underline cursor-pointer focus:outline-none"
                            title={`Open ${claimObj.source_document || 'document'} at page ${Number(claimObj.source_page) === 0 ? 1 : claimObj.source_page}`}
                          >
                            <span>Open in PDF</span>
                          </button>
                        )}
                      </div>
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
                <SourceCard
                  key={idx}
                  source={src}
                  onSelect={() =>
                    onSelectCitation?.({
                      documentId: src.document_id,
                      documentTitle: src.document || src.source_name || 'Document',
                      page: Number(src.page) === 0 ? 1 : (Number(src.page) || 1),
                      passageText: src.passage_text || src.content || '',
                      anchorPhrase: src.anchor_phrase || '',
                      status: 'supported',
                      confidence: src.relevance_score !== undefined ? src.relevance_score : 100,
                    })
                  }
                />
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
