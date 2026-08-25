import client from '@/api/client'

export const lawyersAPI = {
  // My profile
  getMyProfile() {
    return client.get('/lawyers/profile')
  },
  updateProfile(data: Record<string, any>) {
    return client.put('/lawyers/profile', data)
  },
  submitVerification(data: {
    real_name: string
    id_card_front: string
    id_card_back: string
    license_photo: string
    cert_number: string
  }) {
    return client.post('/lawyers/verify', data)
  },

  // Public homepage
  getLawyerHomepage(lawyerId: number) {
    return client.get(`/lawyers/${lawyerId}/homepage`)
  },

  // Law firm
  registerFirm(data: {
    name: string
    license_photo: string
    credit_code: string
    address?: string
    contact_phone?: string
  }) {
    return client.post('/lawyers/firm/register', data)
  },
  joinFirm(firmId: number) {
    return client.post('/lawyers/firm/join', { firm_id: firmId })
  },
  approveMember(memberId: number, approve: boolean) {
    return client.post('/lawyers/firm/members/approve', { member_id: memberId, approve })
  },
  removeMember(memberId: number) {
    return client.delete(`/lawyers/firm/members/${memberId}`)
  },

  // Third-party links
  addThirdPartyLink(data: { platform_type: string; url: string }) {
    return client.post('/lawyers/third-party-links', data)
  },
}
