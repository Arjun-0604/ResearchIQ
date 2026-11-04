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
  downloadExport: async (id, format = 'pdf') => {
    const res = await api.get(`/api/research/${id}/export?format=${format}`, {
      responseType: 'blob',
    })
    const blob = new Blob([res.data])
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `Research_Report_${id}.${format === 'markdown' ? 'md' : format}`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  },
  listenEvents: (taskId, onEvent, onComplete, onError) => {
    const token = localStorage.getItem('token')
    const baseURL = import.meta.env.VITE_API_URL || ''
    const controller = new AbortController()

    fetch(`${baseURL}/api/research/${taskId}/events`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Failed to stream events (HTTP ${response.status})`)
        }
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          buffer += decoder.decode(value, { stream: true })
          const parts = buffer.split('\n\n')
          buffer = parts.pop() // keep trailing incomplete message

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
                if (eventType === 'progress') {
                  onEvent && onEvent(parsed)
                } else if (eventType === 'done') {
                  onComplete && onComplete(parsed)
                }
              } catch (e) {
                // ignore unparseable fragments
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
}
