import client from '@/api/client'

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface UserInfo {
  id: number
  phone: string
  role: string
  is_active: boolean
  email?: string
  avatar_url?: string
  created_at: string
}

export const authAPI = {
  sendSMS(data: { phone: string }) {
    return client.post('/auth/send-sms', data)
  },

  register(data: { phone: string; sms_code: string; password: string; role: string }) {
    return client.post('/auth/register', data) as Promise<{ success: boolean; data: TokenResponse; message: string }>
  },

  login(data: { phone: string; password: string }) {
    return client.post('/auth/login', data) as Promise<{ success: boolean; data: TokenResponse; message: string }>
  },

  refreshToken(data: { refresh_token: string }) {
    return client.post('/auth/refresh', data) as Promise<{ success: boolean; data: TokenResponse; message: string }>
  },

  logout() {
    return client.post('/auth/logout')
  },

  getMe() {
    return client.get('/auth/me') as Promise<{ success: boolean; data: UserInfo }>
  },
}
