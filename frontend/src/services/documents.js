import api from './api'

export const documentService = {
  upload: async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.post('/api/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return res.data
  },
  list: async (search = '') => {
    const res = await api.get('/api/documents/', {
      params: search ? { search } : {},
    })
    return res.data
  },
  getStats: async () => {
    const res = await api.get('/api/documents/stats')
    return res.data
  },
  get: async (id) => {
    const res = await api.get(`/api/documents/${id}`)
    return res.data
  },
  getFileBlob: async (id) => {
    const res = await api.get(`/api/documents/${id}/file`, {
      responseType: 'blob',
    })
    return res.data
  },
  getFileArrayBuffer: async (id) => {
    const res = await api.get(`/api/documents/${id}/file`, {
      responseType: 'arraybuffer',
    })
    return res.data
  },
  remove: async (id) => {
    const res = await api.delete(`/api/documents/${id}`)
    return res.data
  },
  summarize: async (id) => {
    const res = await api.post(`/api/documents/${id}/summarize`)
    return res.data
  },
  compare: async (documentIds) => {
    const res = await api.post('/api/documents/compare', { document_ids: documentIds })
    return res.data
  },
}
