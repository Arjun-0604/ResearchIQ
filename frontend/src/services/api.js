import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let isRedirecting = false

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Only log the user out when the 401 is from application JWT authentication
    // (e.g. invalid, expired, or missing user token), not from bad credentials during login/signup.
    if (error.response?.status === 401) {
      const url = error.config?.url || ''
      const isAuthEntryRequest =
        url.includes('/api/auth/login') ||
        url.includes('/api/auth/register') ||
        url.includes('/api/auth/signup')

      if (!isAuthEntryRequest) {
        localStorage.removeItem('token')
        localStorage.removeItem('user')

        if (
          !isRedirecting &&
          typeof window !== 'undefined' &&
          window.location.pathname !== '/login' &&
          window.location.pathname !== '/signup' &&
          window.location.pathname !== '/'
        ) {
          isRedirecting = true
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(error)
  }
)

export default api
