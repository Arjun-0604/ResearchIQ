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

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Only log the user out when the 401 is from application JWT authentication
    // (e.g. invalid, expired, or missing user token), not from external services.
    if (error.response?.status === 401) {
      const url = error.config?.url || ''
      const isAuthValidationEndpoint =
        url.includes('/api/auth/me') ||
        url.includes('/api/auth/refresh') ||
        error.response?.data?.detail === 'Authentication required' ||
        error.response?.data?.detail === 'Could not validate credentials' ||
        error.response?.data?.detail === 'User not found' ||
        error.response?.data?.detail === 'Invalid authentication scheme'

      if (isAuthValidationEndpoint) {
        localStorage.removeItem('token')
        localStorage.removeItem('user')
        if (
          window.location.pathname !== '/login' &&
          window.location.pathname !== '/signup' &&
          window.location.pathname !== '/'
        ) {
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(error)
  }
)

export default api
