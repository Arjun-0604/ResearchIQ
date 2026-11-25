import React from 'react'
import { Link } from 'react-router-dom'
import {
  Brain,
  FileSearch,
  Database,
  FlaskConical,
  FileText,
  Quote,
  GitCompare,
  MessageSquare,
  Shield,
  ArrowRight,
  Sparkles,
  CheckCircle,
} from 'lucide-react'

export const Landing = () => {
  const features = [
    {
      icon: FileSearch,
      title: 'Intelligent PDF Analysis',
      description: 'Extract, chunk, and index complex research papers, equations, and structures effortlessly.',
    },
    {
      icon: Database,
      title: 'Multi-document RAG',
      description: 'Run deep semantic retrieval queries across one or dozens of uploaded documents simultaneously.',
    },
    {
      icon: FlaskConical,
      title: 'ResearchIQ Agent',
      description: 'Autonomous multi-step research workflows orchestrating document data and live web search via LangGraph.',
    },
    {
      icon: FileText,
      title: 'Document Summarization',
      description: 'Hierarchical map-reduce summarization breaking down abstracts, methodologies, findings, and limits.',
    },
    {
      icon: Quote,
      title: 'Citation-aware Answers',
      description: 'Strict, hallucination-resistant answers with precise page references and document chunk tracking.',
    },
    {
      icon: GitCompare,
      title: 'Document Comparison',
      description: 'Cross-analyze multiple papers to identify differing methodologies, datasets, and key tradeoffs.',
    },
    {
      icon: MessageSquare,
      title: 'Conversation Memory',
      description: 'Persistent conversation threads that keep track of your full exploratory research dialogue.',
    },
    {
      icon: Shield,
      title: 'Secure Authentication',
      description: 'Strict user isolation, JWT token authentication, and private encrypted document data stores.',
    },
  ]

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col selection:bg-blue-600 selection:text-white">
      {/* Navigation */}
      <header className="border-b border-slate-800/80 backdrop-blur-md sticky top-0 z-50 bg-slate-900/80">
        <div className="max-w-7xl mx-auto px-6 h-20 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-lg shadow-blue-500/20">
              <Brain className="w-6 h-6" />
            </div>
            <div>
              <span className="font-bold text-white text-lg tracking-tight">ResearchIQ</span>
              <span className="text-xs text-blue-400 font-semibold block uppercase tracking-wider">AI Document Assistant</span>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <Link
              to="/login"
              className="text-sm font-semibold text-slate-300 hover:text-white px-4 py-2 rounded-xl transition-colors"
            >
              Sign In
            </Link>
            <Link
              to="/signup"
              className="text-sm font-semibold text-white bg-blue-600 hover:bg-blue-500 px-5 py-2.5 rounded-xl shadow-lg shadow-blue-600/25 transition-all"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 md:py-32 px-6 relative overflow-hidden">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-600/10 blur-[140px] rounded-full pointer-events-none" />

        <div className="max-w-5xl mx-auto text-center relative z-10">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-800 border border-slate-700 text-xs font-semibold text-blue-400 mb-8 shadow-sm">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Next-Gen Agentic Document Intelligence</span>
          </div>

          <h1 className="text-4xl sm:text-6xl lg:text-7xl font-extrabold text-white tracking-tight leading-[1.1] mb-8">
            Research smarter. <br />
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 via-indigo-300 to-blue-500">
              Understand documents faster.
            </span>
          </h1>

          <p className="text-lg sm:text-xl text-slate-400 max-w-2xl mx-auto mb-10 leading-relaxed font-normal">
            Upload complex research papers, ask questions with verified page citations, generate hierarchical summaries, compare methodologies, and trigger LangGraph research agents.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link
              to="/signup"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-500 text-white font-semibold px-8 py-4 rounded-2xl shadow-xl shadow-blue-600/30 transition-all text-base group"
            >
              <span>Get Started Free</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </Link>
            <Link
              to="/login"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-slate-800 hover:bg-slate-700/80 text-slate-200 border border-slate-700 font-semibold px-8 py-4 rounded-2xl transition-all text-base"
            >
              Sign In to Workspace
            </Link>
          </div>

          {/* Product UI Preview Mockup */}
          <div className="mt-16 sm:mt-24 p-2 sm:p-4 rounded-3xl bg-slate-800/40 border border-slate-700/60 shadow-2xl backdrop-blur-xl">
            <div className="bg-slate-950 rounded-2xl border border-slate-800 overflow-hidden shadow-inner text-left">
              {/* Browser window header */}
              <div className="h-10 bg-slate-900 border-b border-slate-800 flex items-center px-4 gap-2">
                <div className="w-3 h-3 rounded-full bg-rose-500/80" />
                <div className="w-3 h-3 rounded-full bg-amber-500/80" />
                <div className="w-3 h-3 rounded-full bg-emerald-500/80" />
                <span className="text-xs text-slate-500 font-mono ml-2">research-workspace/agent-analysis</span>
              </div>

              <div className="p-6 grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-800 space-y-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-blue-400">
                    <FileText className="w-4 h-4" />
                    <span>Indexed Papers (3)</span>
                  </div>
                  <div className="space-y-2">
                    <div className="p-2.5 rounded-lg bg-slate-800/80 text-xs text-slate-300 flex justify-between items-center">
                      <span className="truncate">Attention_Is_All_You_Need.pdf</span>
                      <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 rounded">Ready</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-slate-800/80 text-xs text-slate-300 flex justify-between items-center">
                      <span className="truncate">BERT_Pretraining.pdf</span>
                      <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 rounded">Ready</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-slate-800/80 text-xs text-slate-300 flex justify-between items-center">
                      <span className="truncate">LLaMA_Open_Foundation.pdf</span>
                      <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 rounded">Ready</span>
                    </div>
                  </div>
                </div>

                <div className="md:col-span-2 bg-slate-900/60 p-4 rounded-xl border border-slate-800 flex flex-col justify-between">
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-indigo-400">
                      <Sparkles className="w-4 h-4" />
                      <span>Agent Synthesis & Citation Verification</span>
                    </div>
                    <p className="text-xs text-slate-300 leading-relaxed">
                      "Both architectures rely on self-attention, but BERT strictly uses bidirectional encoders whereas the original Transformer applies an encoder-decoder sequence paradigm."
                    </p>
                    <div className="flex gap-2">
                      <span className="text-[10px] px-2 py-1 bg-slate-800 text-slate-400 rounded border border-slate-700">
                        📄 Attention_Is_All_You_Need.pdf (p. 3)
                      </span>
                      <span className="text-[10px] px-2 py-1 bg-slate-800 text-slate-400 rounded border border-slate-700">
                        📄 BERT_Pretraining.pdf (p. 4)
                      </span>
                    </div>
                  </div>
                  <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between text-[11px] text-slate-500">
                    <span>LangGraph Status: Complete</span>
                    <span className="text-emerald-400 font-medium flex items-center gap-1">
                      <CheckCircle className="w-3 h-3" /> Citations Verified
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Grid Section */}
      <section className="py-24 px-6 border-t border-slate-800 bg-slate-950/50">
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <h2 className="text-3xl font-bold text-white tracking-tight mb-4">
              Engineered for Rigorous Scientific & Document Analysis
            </h2>
            <p className="text-slate-400 text-base">
              Built on production-grade RAG, vector stores, and agentic workflows to deliver truthful, reference-backed answers.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feat, idx) => {
              const Icon = feat.icon
              return (
                <div
                  key={idx}
                  className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 hover:border-slate-700 transition-all duration-200 hover:-translate-y-1 flex flex-col justify-between"
                >
                  <div>
                    <div className="w-12 h-12 rounded-xl bg-blue-600/10 border border-blue-500/20 text-blue-400 flex items-center justify-center mb-5">
                      <Icon className="w-6 h-6" />
                    </div>
                    <h3 className="text-base font-semibold text-white mb-2">{feat.title}</h3>
                    <p className="text-xs text-slate-400 leading-relaxed">{feat.description}</p>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="py-20 px-6 border-t border-slate-800 text-center">
        <div className="max-w-3xl mx-auto">
          <h2 className="text-3xl font-bold text-white mb-4">Ready to accelerate your research?</h2>
          <p className="text-slate-400 mb-8 text-base">
            Create an account in seconds and upload your first research paper.
          </p>
          <Link
            to="/signup"
            className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-500 text-white font-semibold px-8 py-4 rounded-2xl shadow-xl shadow-blue-600/25 transition-all text-base"
          >
            <span>Create Free Account</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-800/80 py-8 px-6 text-center text-xs text-slate-500">
        <p>© {new Date().getFullYear()} ResearchIQ — AI-Powered Research Document Assistant. Powered by FastAPI, SQLite (WAL), ChromaDB, LangChain & LangGraph.</p>
      </footer>
    </div>
  )
}
