import client from '@/api/client'

export const knowledgeAPI = {
  // Regulations
  searchRegulations(params: {
    keyword?: string
    category?: string
    authority?: string
    status?: string
    page?: number
    page_size?: number
  }) {
    return client.get('/knowledge/regulations', { params })
  },
  getRegulation(id: number) {
    return client.get(`/knowledge/regulations/${id}`)
  },
  getCategories() {
    return client.get('/knowledge/regulations/categories')
  },

  // Case laws
  searchCases(params: {
    keyword?: string
    cause_of_action?: string
    court_level?: string
    province?: string
    year?: number
    page?: number
    page_size?: number
  }) {
    return client.get('/knowledge/cases', { params })
  },
  getCaseDetail(id: number) {
    return client.get(`/knowledge/cases/${id}`)
  },
  getCauseActions() {
    return client.get('/knowledge/cases/causes')
  },

  // AI Semantic search
  semanticSearch(text: string) {
    return client.post('/knowledge/semantic-search', { text })
  },
}
