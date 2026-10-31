import api from './api'

export const chatService = {
  sendMessage: async (data) => {
    const res = await api.post('/api/chat/', data)
    return res.data
  },
  getConversations: async () => {
    const res = await api.get('/api/chat/conversations')
    return res.data
  },
  getConversation: async (id) => {
    const res = await api.get(`/api/chat/conversations/${id}`)
    return res.data
  },
  renameConversation: async (id, title) => {
    const res = await api.put(`/api/chat/conversations/${id}`, { title })
    return res.data
  },
  deleteConversation: async (id) => {
    const res = await api.delete(`/api/chat/conversations/${id}`)
    return res.data
  },
}
