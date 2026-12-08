import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import request from '../utils/request.js'

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem('token') || '')
  const userInfo = ref(JSON.parse(localStorage.getItem('userInfo') || 'null'))

  const isLoggedIn = computed(() => !!token.value)

  const setToken = (newToken) => {
    token.value = newToken
    localStorage.setItem('token', newToken)
  }

  const setUserInfo = (info) => {
    userInfo.value = info
    localStorage.setItem('userInfo', JSON.stringify(info))
  }

  const logout = () => {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('userInfo')
  }

  const login = async (credentials) => {
    const res = await request.post('/auth/login', credentials)
    const data = res.data || res
    if (data.token) {
      setToken(data.token)
      if (data.user) {
        setUserInfo(data.user)
      }
    }
    return data
  }

  const register = async (data) => {
    const res = await request.post('/auth/register', data)
    return res
  }

  const fetchUserInfo = async () => {
    const res = await request.get('/auth/me')
    const data = res.data || res
    if (data?.id) {
      setUserInfo(data)
    }
    return data
  }

  return {
    token,
    userInfo,
    isLoggedIn,
    setToken,
    setUserInfo,
    logout,
    login,
    register,
    fetchUserInfo
  }
})
