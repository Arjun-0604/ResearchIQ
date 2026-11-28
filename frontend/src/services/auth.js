import api from './api'

export const authService = {
  register: async (data) => {
    const res = await api.post('/api/auth/register', data)
    return res.data
  },
  login: async (data) => {
    const res = await api.post('/api/auth/login', data)
    return res.data
  },
  getMe: async () => {
    const res = await api.get('/api/auth/me')
    return res.data
  },
  logout: async () => {
    const res = await api.post('/api/auth/logout')
    return res.data
  },
  updateProfile: async (data) => {
    const res = await api.put('/api/auth/profile', data)
    return res.data
  },
  changePassword: async (data) => {
    const res = await api.put('/api/auth/change-password', data)
    return res.data
  },
  deleteAccount: async () => {
    const res = await api.delete('/api/auth/account')
    return res.data
  },
  getSettings: async () => {
    const res = await api.get('/api/auth/settings')
    return res.data
  },
  updateSettings: async (data) => {
    const res = await api.put('/api/auth/settings', data)
    return res.data
  },
}
