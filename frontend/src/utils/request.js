import axios from 'axios'

const request = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

request.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

request.interceptors.response.use(
  (response) => {
    if (response.config?.returnRawResponse) {
      return response
    }
    return response.data
  },
  (error) => {
    const isLoginRequest = error.config?.url === '/auth/login'
    const isChangePasswordRequest = error.config?.url === '/auth/change-password'
    if (error.response?.status === 401 && !isLoginRequest && !isChangePasswordRequest) {
      localStorage.removeItem('token')
      localStorage.removeItem('userInfo')
      window.location.href = '/login'
    }
    if (error.response?.data?.message) {
      error.message = error.response.data.message
    }
    return Promise.reject(error)
  }
)

export default request
