import React from 'react'
import ReactMarkdown from 'react-markdown'
import { Bot, User } from 'lucide-react'
import { SourceCard } from './SourceCard'

export const ChatMessage = ({ message }) => {
  const isAssistant = message.role === 'assistant'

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
            {message.content}
          </ReactMarkdown>
        </div>

        {isAssistant && message.sources && message.sources.length > 0 && (
          <div className="mt-4 pt-3 border-t border-slate-100">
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
