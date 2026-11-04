import React, { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  FileText,
  FlaskConical,
  MessageSquare,
  Sparkles,
  UploadCloud,
  ArrowRight,
  Clock,
  CheckCircle2,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { documentService } from '../services/documents'
import { researchService } from '../services/research'
import { chatService } from '../services/chat'
import { DocumentCard } from '../components/DocumentCard'
import { LoadingState } from '../components/LoadingState'
import { EmptyState } from '../components/EmptyState'

export const Dashboard = () => {
  const { user } = useAuth()
  const navigate = useNavigate()

  const [stats, setStats] = useState({
    documents: 0,
    research_tasks: 0,
    messages: 0,
    conversations: 0,
  })
  const [recentDocs, setRecentDocs] = useState([])
  const [recentResearch, setRecentResearch] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const [statsData, docsData, researchData] = await Promise.all([
          documentService.getStats().catch(() => ({})),
          documentService.list().catch(() => []),
          researchService.list().catch(() => []),
        ])

        setStats(statsData || {})
        setRecentDocs((docsData || []).slice(0, 4))
        setRecentResearch((researchData || []).slice(0, 4))
      } finally {
        setLoading(false)
      }
    }
    fetchDashboardData()
  }, [])

  if (loading) {
    return <LoadingState message="Loading your workspace metrics..." />
  }

  const statCards = [
    {
      title: 'Total Documents',
      value: stats.documents || 0,
      icon: FileText,
      color: 'text-blue-600',
      bg: 'bg-blue-50',
    },
    {
      title: 'Research Sessions',
      value: stats.research_tasks || 0,
      icon: FlaskConical,
      color: 'text-indigo-600',
      bg: 'bg-indigo-50',
    },
    {
      title: 'Questions Asked',
      value: stats.messages || 0,
      icon: MessageSquare,
      color: 'text-emerald-600',
      bg: 'bg-emerald-50',
    },
    {
      title: 'Active Conversations',
      value: stats.conversations || 0,
      icon: Sparkles,
      color: 'text-amber-600',
      bg: 'bg-amber-50',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Welcome back, {user?.name || 'Researcher'}
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Analyze literature, ask RAG questions, or launch LangGraph multi-step research.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/documents')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-md shadow-blue-600/20 transition-all"
          >
            <UploadCloud className="w-4 h-4" />
            <span>Upload Document</span>
          </button>
          <button
            onClick={() => navigate('/research')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold transition-all"
          >
            <FlaskConical className="w-4 h-4" />
            <span>New Research</span>
          </button>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {statCards.map((stat, idx) => {
          const Icon = stat.icon
          return (
            <div
              key={idx}
              className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm flex items-center gap-4"
            >
              <div className={`w-12 h-12 rounded-xl ${stat.bg} ${stat.color} flex items-center justify-center flex-shrink-0`}>
                <Icon className="w-6 h-6" />
              </div>
              <div>
                <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{stat.title}</p>
                <h3 className="text-2xl font-bold text-slate-900 mt-0.5">{stat.value}</h3>
              </div>
            </div>
          )
        })}
      </div>

      {/* Main Content Grid: Recent Documents & Recent Research */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Recent Documents */}
        <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-blue-600" />
                <h2 className="text-lg font-bold text-slate-900">Recent Documents</h2>
              </div>
              <Link
                to="/documents"
                className="text-xs font-semibold text-blue-600 hover:underline inline-flex items-center gap-1"
              >
                <span>View all</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {recentDocs.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No documents yet"
                description="Upload research papers or PDFs to start querying."
                action={
                  <button
                    onClick={() => navigate('/documents')}
                    className="text-xs font-semibold text-blue-600 hover:underline"
                  >
                    Upload first document →
                  </button>
                }
              />
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {recentDocs.map((doc) => (
                  <DocumentCard
                    key={doc.id}
                    document={doc}
                    onClick={() => navigate(`/documents/${doc.id}`)}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Recent Research Tasks */}
        <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2">
                <FlaskConical className="w-5 h-5 text-indigo-600" />
                <h2 className="text-lg font-bold text-slate-900">Recent Research Tasks</h2>
              </div>
              <Link
                to="/research"
                className="text-xs font-semibold text-blue-600 hover:underline inline-flex items-center gap-1"
              >
                <span>View all</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {recentResearch.length === 0 ? (
              <EmptyState
                icon={FlaskConical}
                title="No research tasks yet"
                description="Start a multi-agent deep research workflow on any topic or paper."
                action={
                  <button
                    onClick={() => navigate('/research')}
                    className="text-xs font-semibold text-blue-600 hover:underline"
                  >
                    Launch research agent →
                  </button>
                }
              />
            ) : (
              <div className="space-y-3">
                {recentResearch.map((task) => (
                  <div
                    key={task.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => navigate('/research')}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        navigate('/research')
                      }
                    }}
                    aria-label={`Open research on ${task.question}`}
                    className="p-4 rounded-xl border border-slate-200 hover:border-slate-300 hover:bg-slate-50/60 cursor-pointer transition-all flex items-start justify-between gap-3 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <div className="flex-1 overflow-hidden">
                      <h4 className="text-sm font-semibold text-slate-800 truncate">
                        {task.question}
                      </h4>
                      <div className="flex items-center gap-3 text-xs text-slate-400 mt-1">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {new Date(task.created_at).toLocaleDateString()}
                        </span>
                        <span>•</span>
                        <span>{task.selected_documents?.length || 0} documents</span>
                      </div>
                    </div>

                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${
                        task.status === 'complete'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : task.status === 'failed'
                          ? 'bg-rose-50 text-rose-700 border-rose-200'
                          : 'bg-amber-50 text-amber-700 border-amber-200'
                      }`}
                    >
                      {task.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
