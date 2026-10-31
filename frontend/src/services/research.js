import api from './api'

export const researchService = {
  start: async (data) => {
    const res = await api.post('/api/research/', data)
    return res.data
  },
  list: async () => {
    const res = await api.get('/api/research/')
    return res.data
  },
  get: async (id) => {
    const res = await api.get(`/api/research/${id}`)
    return res.data
  },
}
