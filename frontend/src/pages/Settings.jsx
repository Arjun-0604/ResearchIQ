import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  User,
  Shield,
  Sliders,
  LogOut,
  Trash2,
  Lock,
  Save,
  Loader2,
  Brain,
  CheckCircle2,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { authService } from '../services/auth'
import { ConfirmModal } from '../components/ConfirmModal'
import { useToast } from '../components/Toast'

export const Settings = () => {
  const { user, updateUser, logout } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()

  // Profile form state
  const [name, setName] = useState(user?.name || '')
  const [updatingProfile, setUpdatingProfile] = useState(false)

  // Security form state
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [updatingPassword, setUpdatingPassword] = useState(false)

  // Delete account modal state
  const [showDeleteModal, setShowDeleteModal] = useState(false)
  const [deletingAccount, setDeletingAccount] = useState(false)

  // AI Preferences state (persisted via UserSettings API)
  const [temperature, setTemperature] = useState(0.2)
  const [model, setModel] = useState('openrouter/free')
  const [loadingSettings, setLoadingSettings] = useState(false)
  const [savingSettings, setSavingSettings] = useState(false)

  useEffect(() => {
    const loadSettings = async () => {
      try {
        setLoadingSettings(true)
        const data = await authService.getSettings()
        if (data) {
          if (data.default_model) setModel(data.default_model)
          if (typeof data.default_temperature === 'number') setTemperature(data.default_temperature)
        }
      } catch (err) {
        toast.error('Failed to load user settings.')
      } finally {
        setLoadingSettings(false)
      }
    }
    loadSettings()
  }, [])

  const handleUpdateModelSettings = async (e) => {
    e.preventDefault()
    try {
      setSavingSettings(true)
      const updated = await authService.updateSettings({
        default_model: model,
        default_temperature: temperature,
      })
      if (updated) {
        if (updated.default_model) setModel(updated.default_model)
        if (typeof updated.default_temperature === 'number') setTemperature(updated.default_temperature)
      }
      toast.success('Model settings updated successfully!')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update model settings.')
    } finally {
      setSavingSettings(false)
    }
  }

  const handleUpdateProfile = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    try {
      setUpdatingProfile(true)
      const updated = await authService.updateProfile({ name: name.trim() })
      updateUser(updated)
      toast.success('Profile updated successfully!')
    } catch {
      toast.error('Failed to update profile.')
    } finally {
      setUpdatingProfile(false)
    }
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    if (newPassword.length < 8) {
      toast.error('New password must be at least 8 characters long.')
      return
    }
    if (newPassword !== confirmPassword) {
      toast.error('Passwords do not match.')
      return
    }

    try {
      setUpdatingPassword(true)
      await authService.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      toast.success('Password changed successfully!')
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update password.')
    } finally {
      setUpdatingPassword(false)
    }
  }

  const handleDeleteAccount = () => {
    setShowDeleteModal(true)
  }

  const confirmDeleteAccount = async () => {
    try {
      setDeletingAccount(true)
      await authService.deleteAccount()
      toast.success('Account deleted.')
      await logout()
      navigate('/')
    } catch {
      toast.error('Failed to delete account.')
    } finally {
      setDeletingAccount(false)
      setShowDeleteModal(false)
    }
  }

  return (
    <div className="space-y-8 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Settings & Workspace</h1>
        <p className="text-sm text-slate-500 mt-1">
          Manage your account credentials, security preferences, and AI agent configuration.
        </p>
      </div>

      {/* Profile Section */}
      <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
        <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
          <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <User className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-bold text-slate-900 text-base">Personal Profile</h2>
            <p className="text-xs text-slate-400">Update your public identification details</p>
          </div>
        </div>

        <form onSubmit={handleUpdateProfile} className="space-y-4 max-w-xl">
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
              Full Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
              Email Address (Read-only)
            </label>
            <input
              type="email"
              disabled
              value={user?.email || ''}
              className="w-full px-4 py-2.5 bg-slate-100 border border-slate-200 rounded-xl text-sm text-slate-500 cursor-not-allowed"
            />
          </div>

          <button
            type="submit"
            disabled={updatingProfile}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-sm transition-all"
          >
            {updatingProfile ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>Save Profile</span>
          </button>
        </form>
      </div>

      {/* Security Section */}
      <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
        <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <Shield className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-bold text-slate-900 text-base">Security & Password</h2>
            <p className="text-xs text-slate-400">Ensure your account is using a secure password</p>
          </div>
        </div>

        <form onSubmit={handleChangePassword} className="space-y-4 max-w-xl">
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
              Current Password
            </label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
                New Password
              </label>
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Min. 8 characters"
                className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
                Confirm New Password
              </label>
              <input
                type="password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={updatingPassword}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-semibold transition-all"
          >
            {updatingPassword ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Lock className="w-4 h-4" />
            )}
            <span>Update Password</span>
          </button>
        </form>
      </div>

      {/* AI Configuration Section */}
      <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
        <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
          <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <Sliders className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-bold text-slate-900 text-base">AI Model Settings</h2>
            <p className="text-xs text-slate-400">Configure LLM hyperparameters and synthesis behavior</p>
          </div>
        </div>

        <form onSubmit={handleUpdateModelSettings} className="space-y-4 max-w-xl text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
              Default LLM Model
            </label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              disabled={loadingSettings || savingSettings}
              className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
            >
              <option value="openrouter/free">OpenRouter Free Router (Free Tier)</option>
              <option value="openai/gpt-4o-mini">OpenAI GPT-4o Mini (via OpenRouter)</option>
              <option value="anthropic/claude-3.5-haiku">Anthropic Claude 3.5 Haiku</option>
              <option value="meta-llama/llama-3.3-70b-instruct">Meta LLaMA 3.3 70B</option>
            </select>
          </div>

          <div>
            <div className="flex justify-between items-center mb-2">
              <label className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
                Temperature ({temperature})
              </label>
              <span className="text-xs text-slate-400 font-mono">Precise / Academic</span>
            </div>
            <input
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={temperature}
              disabled={loadingSettings || savingSettings}
              onChange={(e) => setTemperature(parseFloat(e.target.value))}
              className="w-full accent-blue-600 cursor-pointer"
            />
          </div>

          <button
            type="submit"
            disabled={loadingSettings || savingSettings}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold shadow-sm transition-all disabled:opacity-50"
          >
            {savingSettings ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>Save Model Settings</span>
          </button>
        </form>
      </div>

      {/* Account Danger Zone */}
      <div className="bg-rose-50/40 p-6 sm:p-8 rounded-3xl border border-rose-200 space-y-4">
        <h2 className="font-bold text-rose-900 text-base">Danger Zone</h2>
        <p className="text-xs text-rose-700">
          Permanently delete your account, indexed ChromaDB vector stores, and all PDF documents.
        </p>

        <div className="flex flex-wrap items-center gap-4 pt-2">
          <button
            onClick={logout}
            className="px-4 py-2.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-white transition-colors"
          >
            Sign Out
          </button>
          <button
            onClick={handleDeleteAccount}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold shadow-sm transition-all"
          >
            <Trash2 className="w-4 h-4" />
            <span>Delete Account & Wipe Data</span>
          </button>
        </div>
      </div>

      {/* Delete Account Confirmation Modal */}
      <ConfirmModal
        isOpen={showDeleteModal}
        title="Permanently Delete Account"
        message="Are you sure you want to delete your ResearchIQ account? This will permanently wipe all your uploaded PDFs, indexed vector embeddings, conversation history, and research dossiers. This action cannot be undone."
        confirmText="Permanently Delete Account"
        cancelText="Keep Account"
        variant="danger"
        loading={deletingAccount}
        onConfirm={confirmDeleteAccount}
        onCancel={() => !deletingAccount && setShowDeleteModal(false)}
      />
    </div>
  )
}
