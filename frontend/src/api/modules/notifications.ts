import client from '@/api/client'

export const notificationsAPI = {
  list(params?: { is_read?: boolean; type?: string; page?: number; page_size?: number }) {
    return client.get('/notifications/', { params })
  },
  getUnreadCount() {
    return client.get('/notifications/unread-count')
  },
  markRead(id: number) {
    return client.put(`/notifications/${id}/read`)
  },
  markAllRead() {
    return client.put('/notifications/read-all')
  },
}
