import React, { useState, useEffect, useRef, lazy, Suspense } from 'react'
import {
  MessageSquare,
  Plus,
  Trash2,
  SendHorizontal,
  Bot,
  FileText,
  Sparkles,
  Loader2,
  CheckSquare,
  Square,
  Edit2,
  Check,
  Mic,
  MicOff,
  PanelLeft,
  X,
} from 'lucide-react'
import { chatService } from '../services/chat'
import { documentService } from '../services/documents'
import { ChatMessage } from '../components/ChatMessage'
import { LoadingState } from '../components/LoadingState'
import { EmptyState } from '../components/EmptyState'
import { ConfirmModal } from '../components/ConfirmModal'
import { useToast } from '../components/Toast'

const PDFViewerModal = lazy(() =>
  import('../components/PDFViewerModal').then((m) => ({
    default: m.PDFViewerModal,
  }))
)

export const Chat = () => {
  const toast = useToast()

  const [conversations, setConversations] = useState([])
  const [activeConvId, setActiveConvId] = useState(null)
  const [messages, setMessages] = useState([])
  const [documents, setDocuments] = useState([])
  const [selectedDocIds, setSelectedDocIds] = useState([])
  const [inputMessage, setInputMessage] = useState('')
  const [sending, setSending] = useState(false)
  const [loadingConv, setLoadingConv] = useState(false)
  const [renamingId, setRenamingId] = useState(null)
  const [renameTitle, setRenameTitle] = useState('')
  const [isListening, setIsListening] = useState(false)

  // Mobile layout state
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)

  // Deletion modal state
  const [deleteConvTarget, setDeleteConvTarget] = useState(null)
  const [deletingConv, setDeletingConv] = useState(false)

  // PDF Viewer deep-linking state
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

  const handleOpenPDFViewer = (citation) => {
    if (!citation || !citation.documentId) {
      toast.error('Document reference is not available.')
      return
    }

    const rawPage = Number(citation.page)
    const validPage = !isNaN(rawPage) && rawPage > 0 ? rawPage : 1

    const rawConf = citation.confidence
    const validConf = typeof rawConf === 'number'
      ? (rawConf <= 1 && rawConf > 0 ? Math.round(rawConf * 100) : rawConf)
      : 100

    setViewerState({
      isOpen: true,
      documentId: citation.documentId,
      documentTitle: citation.documentTitle || 'Document',
      initialPage: validPage,
      passageText: citation.passageText || '',
      anchorPhrase: citation.anchorPhrase || '',
      claim: citation.claim || '',
      status: citation.status || 'supported',
      confidence: validConf,
    })
  }

  const handleClosePDFViewer = () => {
    setViewerState((prev) => ({ ...prev, isOpen: false }))
  }

  const messagesEndRef = useRef(null)
  const recognitionRef = useRef(null)

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition()
      recognition.continuous = false
      recognition.interimResults = true
      recognition.lang = 'en-US'

      recognition.onstart = () => {
        setIsListening(true)
      }

      recognition.onresult = (event) => {
        const transcript = Array.from(event.results)
          .map((result) => result[0])
          .map((result) => result.transcript)
          .join('')
        setInputMessage(transcript)
      }

      recognition.onerror = (event) => {
        setIsListening(false)
        if (event.error !== 'no-speech') {
          toast.error(`Microphone error: ${event.error}`)
        }
      }

      recognition.onend = () => {
        setIsListening(false)
      }

      recognitionRef.current = recognition
    }
  }, [])

  const toggleVoiceInput = () => {
    if (!recognitionRef.current) {
      toast.error('Voice input is not supported in this browser. Please use Chrome, Edge, or Safari.')
      return
    }

    if (isListening) {
      recognitionRef.current.stop()
      setIsListening(false)
    } else {
      try {
        recognitionRef.current.start()
      } catch (err) {
        recognitionRef.current.stop()
        setIsListening(false)
      }
    }
  }

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, sending])

  // Load conversations and user documents on mount
  useEffect(() => {
    const initChat = async () => {
      try {
        const [convs, docs] = await Promise.all([
          chatService.getConversations().catch(() => []),
          documentService.list().catch(() => []),
        ])
        setConversations(convs)
        setDocuments(docs)

        if (convs.length > 0) {
          loadConversation(convs[0].id)
        }
      } catch {
        toast.error('Failed to load chat data.')
      }
    }
    initChat()
  }, [])

  const loadConversation = async (id) => {
    try {
      setActiveConvId(id)
      setLoadingConv(true)
      const data = await chatService.getConversation(id)
      setMessages(data.messages || [])
    } catch {
      toast.error('Failed to load conversation messages.')
    } finally {
      setLoadingConv(false)
    }
  }

  const handleNewChat = () => {
    setActiveConvId(null)
    setMessages([])
  }

  const handleSendMessage = async (e) => {
    e.preventDefault()
    if (!inputMessage.trim() || sending) return

    const questionText = inputMessage.trim()
    setInputMessage('')

    // Append optimistic user message and placeholder assistant message for streaming
    const tempUserMsg = {
      role: 'user',
      content: questionText,
      created_at: new Date().toISOString(),
    }
    const tempAssistantMsg = {
      role: 'assistant',
      content: '',
      sources: [],
      verification: null,
      created_at: new Date().toISOString(),
    }

    setMessages((prev) => [...prev, tempUserMsg, tempAssistantMsg])
    setSending(true)

    chatService.sendMessageStream(
      {
        message: questionText,
        conversation_id: activeConvId,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : undefined,
      },
      (meta) => {
        // Metadata event with sources and conversation_id
        if (meta.conversation_id && !activeConvId) {
          setActiveConvId(meta.conversation_id)
          chatService.getConversations().then(setConversations).catch(() => {})
        }
        if (meta.sources) {
          setMessages((prev) => {
            if (prev.length === 0) return prev
            const next = [...prev]
            const lastIdx = next.length - 1
            const last = next[lastIdx]
            if (last && last.role === 'assistant') {
              next[lastIdx] = { ...last, sources: meta.sources }
            }
            return next
          })
        }
      },
      (token) => {
        // Token chunk streaming
        setMessages((prev) => {
          if (prev.length === 0) return prev
          const next = [...prev]
          const lastIdx = next.length - 1
          const last = next[lastIdx]
          if (last && last.role === 'assistant') {
            next[lastIdx] = { ...last, content: (last.content || '') + token }
          }
          return next
        })
      },
      (verification) => {
        // Citation verification result
        setMessages((prev) => {
          if (prev.length === 0) return prev
          const next = [...prev]
          const lastIdx = next.length - 1
          const last = next[lastIdx]
          if (last && last.role === 'assistant') {
            next[lastIdx] = { ...last, verification: verification }
          }
          return next
        })
      },
      () => {
        // Stream completed
        setSending(false)
      },
      (err) => {
        // Error event
        toast.error(err.message || 'Failed to stream answer from AI.')
        setMessages((prev) => {
          const next = [...prev]
          const last = next[next.length - 1]
          if (last && last.role === 'assistant' && !last.content) {
            // Remove empty placeholder if nothing was received
            return next.slice(0, next.length - 1)
          }
          return next
        })
        setSending(false)
      }
    )
  }

  const handleDeleteConversation = (e, id) => {
    e.stopPropagation()
    const conv = conversations.find((c) => c.id === id)
    setDeleteConvTarget(conv || { id, title: 'this conversation' })
  }

  const confirmDeleteConversation = async () => {
    if (!deleteConvTarget) return
    try {
      setDeletingConv(true)
      await chatService.deleteConversation(deleteConvTarget.id)
      toast.success('Conversation deleted.')
      const remaining = conversations.filter((c) => c.id !== deleteConvTarget.id)
      setConversations(remaining)
      if (activeConvId === deleteConvTarget.id) {
        if (remaining.length > 0) {
          loadConversation(remaining[0].id)
        } else {
          handleNewChat()
        }
      }
      setDeleteConvTarget(null)
    } catch {
      toast.error('Failed to delete conversation.')
    } finally {
      setDeletingConv(false)
    }
  }

  const handleRename = async (e, id) => {
    e.stopPropagation()
    if (!renameTitle.trim()) return
    try {
      await chatService.renameConversation(id, renameTitle.trim())
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title: renameTitle.trim() } : c))
      )
      setRenamingId(null)
      toast.success('Conversation renamed.')
    } catch {
      toast.error('Failed to rename conversation.')
    }
  }

  const toggleDocSelection = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    )
  }

  return (
    <div className="h-[calc(100vh-6rem)] flex flex-col md:flex-row bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden relative">
      {/* Mobile Drawer Backdrop */}
      {mobileSidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-sm md:hidden animate-in fade-in duration-200"
          onClick={() => setMobileSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Left Conversations & Document Filter Sidebar */}
      <div
        className={`fixed inset-y-0 left-0 z-50 w-80 max-w-[85vw] bg-slate-50 border-r border-slate-200 flex flex-col justify-between overflow-hidden transition-transform duration-300 ease-in-out md:relative md:inset-auto md:z-auto md:translate-x-0 ${
          mobileSidebarOpen
            ? 'translate-x-0 shadow-2xl flex'
            : '-translate-x-full hidden md:flex md:translate-x-0'
        }`}
      >
        <div className="p-4 space-y-4 flex-1 flex flex-col overflow-hidden">
          {/* Mobile drawer header */}
          <div className="flex items-center justify-between md:hidden pb-2 border-b border-slate-200">
            <span className="font-bold text-slate-800 text-sm">Research Threads</span>
            <button
              onClick={() => setMobileSidebarOpen(false)}
              className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-200"
              aria-label="Close threads panel"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* New Chat Button */}
          <button
            onClick={() => {
              handleNewChat()
              setMobileSidebarOpen(false)
            }}
            className="w-full flex items-center justify-center gap-2 py-3 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-2xl text-sm font-semibold shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <Plus className="w-4 h-4" />
            <span>New Research Chat</span>
          </button>

          {/* Conversations List */}
          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            <p className="text-[11px] font-semibold uppercase text-slate-400 tracking-wider px-2 mb-2">
              Recent Threads
            </p>
            {conversations.length === 0 ? (
              <p className="text-xs text-slate-400 italic px-2 py-4">No active conversations</p>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.id === activeConvId
                const isEditing = renamingId === conv.id
                return (
                  <div
                    key={conv.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => {
                      loadConversation(conv.id)
                      setMobileSidebarOpen(false)
                    }}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        loadConversation(conv.id)
                        setMobileSidebarOpen(false)
                      }
                    }}
                    className={`group relative flex items-center justify-between p-3 rounded-xl cursor-pointer text-xs font-medium transition-all focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                      isActive
                        ? 'bg-blue-100/70 text-blue-900 font-semibold'
                        : 'text-slate-600 hover:bg-slate-200/50 hover:text-slate-900'
                    }`}
                  >
                    <div className="flex items-center gap-2.5 overflow-hidden flex-1 mr-2">
                      <MessageSquare className="w-3.5 h-3.5 flex-shrink-0 text-slate-400" />
                      {isEditing ? (
                        <div className="flex items-center gap-1 w-full" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="text"
                            value={renameTitle}
                            onChange={(e) => setRenameTitle(e.target.value)}
                            className="w-full px-2 py-1 text-xs border rounded bg-white"
                            autoFocus
                            aria-label="Conversation title"
                          />
                          <button
                            onClick={(e) => handleRename(e, conv.id)}
                            className="p-1 hover:text-blue-600"
                            aria-label="Save title"
                          >
                            <Check className="w-3 h-3" />
                          </button>
                        </div>
                      ) : (
                        <span className="truncate" title={conv.title}>
                          {conv.title}
                        </span>
                      )}
                    </div>

                    {!isEditing && (
                      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                        <button
                          onClick={(e) => {
                            e.stopPropagation()
                            setRenamingId(conv.id)
                            setRenameTitle(conv.title)
                          }}
                          className="p-1 text-slate-400 hover:text-slate-700"
                          title="Rename"
                          aria-label="Rename conversation"
                        >
                          <Edit2 className="w-3 h-3" />
                        </button>
                        <button
                          onClick={(e) => handleDeleteConversation(e, conv.id)}
                          className="p-1 text-slate-400 hover:text-rose-600"
                          title="Delete"
                          aria-label="Delete conversation"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>

          {/* Document Scope Filter */}
          <div className="pt-3 border-t border-slate-200">
            <p className="text-[11px] font-semibold uppercase text-slate-400 tracking-wider px-2 mb-2 flex items-center justify-between">
              <span>Scope to Documents</span>
              {selectedDocIds.length > 0 && (
                <button
                  onClick={() => setSelectedDocIds([])}
                  className="text-[10px] text-blue-600 lowercase font-normal hover:underline"
                >
                  Clear ({selectedDocIds.length})
                </button>
              )}
            </p>
            <div className="max-h-36 overflow-y-auto space-y-1 pr-1">
              {documents.length === 0 ? (
                <p className="text-xs text-slate-400 italic px-2">No documents indexed</p>
              ) : (
                documents.map((doc) => {
                  const isSelected = selectedDocIds.includes(doc.id)
                  return (
                    <div
                      key={doc.id}
                      role="checkbox"
                      aria-checked={isSelected}
                      tabIndex={0}
                      onClick={() => toggleDocSelection(doc.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault()
                          toggleDocSelection(doc.id)
                        }
                      }}
                      className={`flex items-center gap-2 p-2 rounded-lg text-xs cursor-pointer select-none transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                        isSelected
                          ? 'bg-blue-50 text-blue-900 font-medium'
                          : 'text-slate-600 hover:bg-slate-200/50'
                      }`}
                    >
                      {isSelected ? (
                        <CheckSquare className="w-3.5 h-3.5 text-blue-600 flex-shrink-0" />
                      ) : (
                        <Square className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                      )}
                      <span className="truncate" title={doc.original_filename}>
                        {doc.original_filename}
                      </span>
                    </div>
                  )
                })
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Main Chat Interface */}
      <div className="flex-1 flex flex-col justify-between bg-slate-50/40 overflow-hidden">
        {/* Mobile Header with Thread Drawer Toggle */}
        <div className="md:hidden flex items-center justify-between p-3 bg-white border-b border-slate-200 z-10">
          <button
            onClick={() => setMobileSidebarOpen(true)}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors"
            aria-label="Open research threads"
          >
            <PanelLeft className="w-4 h-4 text-blue-600" />
            <span>Threads ({conversations.length})</span>
          </button>

          <span className="text-xs text-slate-500 truncate max-w-[180px] font-medium">
            {conversations.find((c) => c.id === activeConvId)?.title || 'New Chat'}
          </span>

          <button
            onClick={handleNewChat}
            className="p-1.5 rounded-xl bg-blue-50 text-blue-600 hover:bg-blue-100 transition-colors"
            title="New Chat"
            aria-label="New research chat"
          >
            <Plus className="w-4 h-4" />
          </button>
        </div>
        {/* Messages Scroll Area */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6">
          {loadingConv ? (
            <LoadingState message="Loading conversation messages..." />
          ) : messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 max-w-md mx-auto">
              <div className="w-14 h-14 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center mb-4">
                <Sparkles className="w-7 h-7" />
              </div>
              <h3 className="text-lg font-bold text-slate-800 mb-1">
                Ask anything about your documents
              </h3>
              <p className="text-xs text-slate-500 mb-6">
                Queries will retrieve semantic passages from your vector store and provide answers backed with verifiable page citations.
              </p>
              {selectedDocIds.length > 0 && (
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-blue-100 text-blue-800 text-xs font-semibold">
                  <FileText className="w-3.5 h-3.5" />
                  <span>Scoped to {selectedDocIds.length} document(s)</span>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-4 max-w-4xl mx-auto">
              {messages.map((msg, idx) => (
                <ChatMessage key={idx} message={msg} onSelectCitation={handleOpenPDFViewer} />
              ))}
              {sending && (
                <div className="flex gap-3 items-center text-xs text-slate-400 animate-pulse my-4">
                  <div className="w-8 h-8 rounded-xl bg-blue-600 text-white flex items-center justify-center">
                    <Bot className="w-4 h-4" />
                  </div>
                  <span>Synthesizing response & verifying citations...</span>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Bar */}
        <div className="p-4 bg-white border-t border-slate-200">
          <form onSubmit={handleSendMessage} className="max-w-4xl mx-auto flex items-center gap-2 sm:gap-3">
            <div className="relative flex-1">
              <input
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                placeholder={
                  isListening
                    ? 'Listening... speak your research question now...'
                    : selectedDocIds.length > 0
                    ? `Ask question across ${selectedDocIds.length} selected document(s)...`
                    : 'Ask anything across all indexed research documents...'
                }
                className={`w-full py-3 pl-4 pr-12 rounded-2xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all ${
                  isListening
                    ? 'bg-red-50/60 border-2 border-red-400 text-red-900 placeholder-red-400'
                    : 'bg-slate-100 focus:bg-white text-slate-800'
                }`}
              />
              <button
                type="button"
                onClick={toggleVoiceInput}
                className={`absolute right-2.5 top-1/2 -translate-y-1/2 p-2 rounded-xl transition-all ${
                  isListening
                    ? 'bg-red-500 text-white animate-pulse shadow-md shadow-red-500/30'
                    : 'text-slate-400 hover:text-blue-600 hover:bg-slate-200/60'
                }`}
                title={isListening ? 'Stop listening' : 'Speak your question (Voice Command)'}
              >
                {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              </button>
            </div>

            <button
              type="submit"
              disabled={!inputMessage.trim() || sending}
              className="p-3 bg-blue-600 hover:bg-blue-700 text-white rounded-2xl disabled:opacity-40 shadow-md shadow-blue-600/20 transition-all flex-shrink-0"
              title="Send message"
            >
              {sending ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <SendHorizontal className="w-5 h-5" />
              )}
            </button>
          </form>
        </div>
      </div>

      {/* Delete Conversation Confirmation Modal */}
      <ConfirmModal
        isOpen={Boolean(deleteConvTarget)}
        title="Delete Conversation"
        message={`Are you sure you want to delete "${deleteConvTarget?.title || 'this conversation'}"? All chat history and assistant responses will be permanently removed.`}
        confirmText="Delete Conversation"
        cancelText="Cancel"
        variant="danger"
        loading={deletingConv}
        onConfirm={confirmDeleteConversation}
        onCancel={() => !deletingConv && setDeleteConvTarget(null)}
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
