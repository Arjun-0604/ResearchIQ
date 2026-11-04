import api from './api'

export const chatService = {
  sendMessage: async (data) => {
    const res = await api.post('/api/chat/', data)
    return res.data
  },
  sendMessageStream: (data, onMetadata, onToken, onVerification, onDone, onError) => {
    const token = localStorage.getItem('token')
    const baseURL = import.meta.env.VITE_API_URL || ''
    const controller = new AbortController()

    fetch(`${baseURL}/api/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(data),
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          const errData = await response.json().catch(() => ({}))
          throw new Error(errData.detail || `Chat request failed (HTTP ${response.status})`)
        }
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          buffer += decoder.decode(value, { stream: true })
          const parts = buffer.split('\n\n')
          buffer = parts.pop()

          for (const part of parts) {
            const lines = part.split('\n')
            let eventType = 'message'
            let eventData = ''

            for (const line of lines) {
              if (line.startsWith('event: ')) {
                eventType = line.substring(7).trim()
              } else if (line.startsWith('data: ')) {
                eventData = line.substring(6).trim()
              }
            }

            if (eventData) {
              try {
                const parsed = JSON.parse(eventData)
                if (eventType === 'metadata') {
                  onMetadata && onMetadata(parsed)
                } else if (eventType === 'token') {
                  onToken && onToken(parsed.content)
                } else if (eventType === 'verification') {
                  onVerification && onVerification(parsed)
                } else if (eventType === 'done') {
                  onDone && onDone(parsed)
                } else if (eventType === 'error') {
                  onError && onError(new Error(parsed.detail || 'Streaming failed'))
                }
              } catch (e) {
                // Ignore parse errors on individual frames
              }
            }
          }
        }
      })
      .catch((err) => {
        if (err.name !== 'AbortError') {
          onError && onError(err)
        }
      })

    return () => controller.abort()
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
