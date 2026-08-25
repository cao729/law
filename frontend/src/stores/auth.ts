import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authAPI } from '@/api/modules/auth'
import { router } from '@/router'
import client, { ensureFreshAccessToken } from '@/api/client'

interface UserInfo {
  id: number
  phone: string
  role: 'USER' | 'LAWYER' | 'ADMIN'
  is_active: boolean
  email?: string
  avatar_url?: string
  created_at: string
}

export const useAuthStore = defineStore('auth', () => {
  // State
  const user = ref<UserInfo | null>(null)
  const accessToken = ref<string | null>(localStorage.getItem('access_token'))
  const refreshToken = ref<string | null>(localStorage.getItem('refresh_token'))

  // Getters
  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const userRole = computed(() => user.value?.role ?? null)
  const unreadCount = ref(0)
  const isReady = ref(false)

  async function fetchUnreadCount() {
    try {
      const res = await client.get('/notifications/unread-count')
      unreadCount.value = res.data?.unread_count || 0
    } catch { unreadCount.value = 0 }
  }

  // Restore session on page load
  async function restoreSession() {
    if (accessToken.value && !user.value) {
      try { await fetchUser() } catch { clearAuth() }
    }
    isReady.value = true
  }

  // Actions
  function setTokens(access: string, refresh: string) {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem('access_token', access)
    localStorage.setItem('refresh_token', refresh)
    sessionStorage.setItem('access_token', access)
    sessionStorage.setItem('refresh_token', refresh)
  }

  function clearAuth() {
    user.value = null
    accessToken.value = null
    refreshToken.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    sessionStorage.removeItem('access_token')
    sessionStorage.removeItem('refresh_token')
  }

  async function login(phone: string, password: string) {
    const res = await authAPI.login({ phone, password })
    if (!res?.success || !res?.data) {
      throw new Error(res?.message || (res as any)?.detail || '登录失败，请稍后重试')
    }
    setTokens(res.data.access_token, res.data.refresh_token)
    await fetchUser()
    if (!user.value) throw new Error('登录后获取用户信息失败，请重试')
  }

  async function register(params: { phone: string; sms_code: string; password: string; role: string }) {
    const res = await authAPI.register(params)
    if (!res?.success || !res?.data) {
      throw new Error(res?.message || (res as any)?.detail || '注册失败，请稍后重试')
    }
    setTokens(res.data.access_token, res.data.refresh_token)
    await fetchUser()
  }

  async function fetchUser() {
    if (!accessToken.value) return
    try {
      const freshToken = await ensureFreshAccessToken()
      if (freshToken && freshToken !== accessToken.value) accessToken.value = freshToken
      const res = await authAPI.getMe()
      if (!res?.success || !res?.data) throw new Error('Failed to fetch current user')
      user.value = res.data as UserInfo
    } catch {
      clearAuth()
    }
  }

  async function refreshAccessToken() {
    if (!refreshToken.value) throw new Error('No refresh token')
    const res = await authAPI.refreshToken({ refresh_token: refreshToken.value })
    if (!res?.success || !res?.data) throw new Error(res?.message || 'Token 刷新失败')
    setTokens(res.data.access_token, res.data.refresh_token)
  }

  async function logout() {
    try {
      await authAPI.logout()
    } finally {
      clearAuth()
      router.push('/login')
    }
  }

  return {
    user,
    accessToken,
    refreshToken,
    unreadCount,
    fetchUnreadCount,
    isAuthenticated,
    userRole,
    isReady,
    restoreSession,
    setTokens,
    clearAuth,
    login,
    register,
    fetchUser,
    refreshAccessToken,
    logout,
  }
})
