import client from '@/api/client'

export const documentsAPI = {
  // Templates
  listTemplates(category?: string) {
    return client.get('/documents/templates', { params: { category } })
  },
  getTemplateCategories() {
    return client.get('/documents/templates/categories')
  },

  // Document CRUD
  create(data: { template_id: number; title?: string; case_id?: number }) {
    return client.post('/documents/', data)
  },
  list(params: { status?: string; case_id?: number; page?: number; page_size?: number }) {
    return client.get('/documents/', { params })
  },
  get(id: number) {
    return client.get(`/documents/${id}`)
  },
  updateContent(id: number, content: Record<string, any>) {
    return client.put(`/documents/${id}/content`, { content })
  },
  finalize(id: number) {
    return client.post(`/documents/${id}/finalize`)
  },

  // AI Generation
  generate(id: number, params: Record<string, any>) {
    return client.post(`/documents/${id}/generate`, { params })
  },

  // Annotations
  addAnnotation(docId: number, data: { content: string; anchor_position?: number; parent_id?: number }) {
    return client.post(`/documents/${docId}/annotations`, data)
  },
  resolveAnnotation(docId: number, annotationId: number) {
    return client.put(`/documents/${docId}/annotations/${annotationId}/resolve`)
  },

  // Compliance check
  runComplianceCheck(id: number) {
    return client.post(`/documents/${id}/compliance-check`)
  },
}
