import React, { useState } from 'react'
import { UploadCloud, FileText, Loader2, AlertCircle } from 'lucide-react'

export const UploadBox = ({ onUpload, loading }) => {
  const [dragActive, setDragActive] = useState(false)
  const [error, setError] = useState('')

  const handleDrag = (e) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true)
    } else if (e.type === 'dragleave') {
      setDragActive(false)
    }
  }

  const validateAndUpload = (file) => {
    setError('')
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Please select a valid PDF file.')
      return
    }
    if (file.size > 20 * 1024 * 1024) {
      setError('File exceeds the 20 MB size limit.')
      return
    }
    onUpload(file)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndUpload(e.dataTransfer.files[0])
    }
  }

  const handleChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndUpload(e.target.files[0])
    }
  }

  return (
    <div className="w-full">
      <div
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        className={`relative border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-200 flex flex-col items-center justify-center ${
          dragActive
            ? 'border-blue-500 bg-blue-50/50'
            : 'border-slate-300 hover:border-slate-400 bg-slate-50/50'
        } ${loading ? 'opacity-60 pointer-events-none' : ''}`}
      >
        <input
          type="file"
          id="pdf-upload"
          aria-label="Upload PDF research document"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={handleChange}
          disabled={loading}
        />

        <div className="w-14 h-14 rounded-2xl bg-white shadow-sm border border-slate-200 flex items-center justify-center text-blue-600 mb-4">
          {loading ? (
            <Loader2 className="w-7 h-7 animate-spin" />
          ) : (
            <UploadCloud className="w-7 h-7" />
          )}
        </div>

        <h4 className="text-base font-semibold text-slate-800 mb-1">
          {loading ? 'Processing Document...' : 'Upload research paper or document'}
        </h4>
        <p className="text-sm text-slate-500 mb-4">
          Drag & drop your PDF file here, or{' '}
          <label
            htmlFor="pdf-upload"
            className="text-blue-600 font-semibold cursor-pointer hover:underline"
          >
            browse files
          </label>
        </p>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <FileText className="w-3.5 h-3.5" />
          <span>PDF up to 20 MB supported</span>
        </div>
      </div>

      {error && (
        <div className="mt-3 flex items-center gap-2 text-sm text-rose-600 bg-rose-50 p-3 rounded-xl border border-rose-200">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  )
}
