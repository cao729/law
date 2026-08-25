import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { lawyersAPI } from '@/api/modules/lawyers'

interface LawyerProfile {
  id: number
  user_id: number
  real_name: string | null
  cert_number: string | null
  verify_status: string
  reject_reason: string | null
  practice_years: number
  specialties: string[] | null
  lawyer_type: string | null
  homepage_phone_public: boolean
  bio: string | null
  representative_cases: any[] | null
  avatar_url: string | null
  firm: { id: number; name: string } | null
  third_party_links: any[]
}

export const useLawyerStore = defineStore('lawyer', () => {
  const profile = ref<LawyerProfile | null>(null)
  const loading = ref(false)

  const isVerified = computed(() => profile.value?.verify_status === 'APPROVED')
  const isPending = computed(() => profile.value?.verify_status === 'REVIEWING')

  async function fetchProfile() {
    loading.value = true
    try {
      const res = await lawyersAPI.getMyProfile()
      profile.value = res.data as LawyerProfile
    } finally {
      loading.value = false
    }
  }

  async function updateProfile(data: Record<string, any>) {
    const res = await lawyersAPI.updateProfile(data)
    await fetchProfile()
    return res
  }

  async function submitVerification(data: {
    real_name: string
    id_card_front: string
    id_card_back: string
    license_photo: string
    cert_number: string
  }) {
    const res = await lawyersAPI.submitVerification(data)
    await fetchProfile()
    return res
  }

  return {
    profile,
    loading,
    isVerified,
    isPending,
    fetchProfile,
    updateProfile,
    submitVerification,
  }
})
