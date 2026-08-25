import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

// Layouts
import PublicLayout from '@/layouts/PublicLayout.vue'
import UserLayout from '@/layouts/UserLayout.vue'
import LawyerLayout from '@/layouts/LawyerLayout.vue'
import AdminLayout from '@/layouts/AdminLayout.vue'

const routes: RouteRecordRaw[] = [
  // Public routes
  {
    path: '/',
    component: PublicLayout,
    children: [
      { path: '', name: 'Home', component: () => import('@/views/public/HomePage.vue') },
      { path: 'login', name: 'Login', component: () => import('@/views/public/LoginPage.vue') },
      { path: 'register', name: 'Register', component: () => import('@/views/public/RegisterPage.vue') },
      { path: 'payment/result', name: 'PaymentResult', component: () => import('@/views/public/PaymentResultPage.vue') },
    ],
  },

  // User routes (普通用户)
  {
    path: '/user',
    component: UserLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/user/home' },
      { path: 'home', name: 'UserHome', component: () => import('@/views/user/HomePage.vue'), meta: { requiresAuth: true } },
      { path: 'lawyers', name: 'UserLawyers', component: () => import('@/views/user/LawyerListPage.vue') },
      { path: 'lawyers/:id', name: 'LawyerDetail', component: () => import('@/views/user/LawyerDetailPage.vue') },
      { path: 'consultations', name: 'UserConsultations', component: () => import('@/views/user/ConsultationListPage.vue') },
      { path: 'documents', name: 'UserDocuments', component: () => import('@/views/user/DocumentListPage.vue') },
      { path: 'settings', name: 'UserSettings', component: () => import('@/views/user/SettingsPage.vue') },
      { path: 'favorites', name: 'UserFavorites', component: () => import('@/views/user/FavoritesPage.vue') },
      { path: 'knowledge', name: 'UserKnowledge', component: () => import('@/views/user/KnowledgePage.vue') },
    ],
  },

  // Lawyer routes (律师工作台)
  {
    path: '/lawyer',
    component: LawyerLayout,
    meta: { requiresAuth: true, role: 'LAWYER' },
    children: [
      { path: '', redirect: '/lawyer/dashboard' },
      { path: 'dashboard', name: 'LawyerDashboard', component: () => import('@/views/lawyer/DashboardPage.vue') },
      { path: 'profile', name: 'LawyerProfile', component: () => import('@/views/lawyer/ProfilePage.vue') },
      { path: 'cases', name: 'LawyerCases', component: () => import('@/views/lawyer/CaseListPage.vue') },
      { path: 'cases/:id', name: 'CaseDetail', component: () => import('@/views/lawyer/CaseDetailPage.vue') },
      { path: 'documents', name: 'LawyerDocuments', component: () => import('@/views/lawyer/DocumentWorkbench.vue') },
      { path: 'documents/:id', name: 'DocumentEditor', component: () => import('@/views/lawyer/DocumentEditorPage.vue') },
      { path: 'consultations', name: 'LawyerConsultations', component: () => import('@/views/lawyer/ConsultationManagePage.vue') },
      { path: 'team', name: 'LawyerTeam', component: () => import('@/views/lawyer/TeamPage.vue') },
      { path: 'billing', name: 'LawyerBilling', component: () => import('@/views/lawyer/BillingPage.vue') },
      { path: 'analytics', name: 'LawyerAnalytics', component: () => import('@/views/lawyer/AnalyticsPage.vue') },
      { path: 'messages', name: 'LawyerMessages', component: () => import('@/views/lawyer/MessagesPage.vue') },
      { path: 'knowledge', name: 'LawyerKnowledge', component: () => import('@/views/user/KnowledgePage.vue') },
    ],
  },

  // Admin routes
  {
    path: '/admin',
    component: AdminLayout,
    meta: { requiresAuth: true, role: 'ADMIN' },
    children: [
      { path: '', redirect: '/admin/users' },
      { path: 'users', name: 'AdminUsers', component: () => import('@/views/admin/UserManagePage.vue') },
      { path: 'lawyers', name: 'AdminLawyers', component: () => import('@/views/admin/LawyerReviewPage.vue') },
      { path: 'law-firms', name: 'AdminFirms', component: () => import('@/views/admin/FirmReviewPage.vue') },
      { path: 'operations', name: 'AdminOps', component: () => import('@/views/admin/OperationsPage.vue') },
    ],
  },

  // 404
  { path: '/:pathMatch(.*)*', name: 'NotFound', component: () => import('@/views/public/NotFoundPage.vue') },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

// Navigation guard
router.beforeEach(async (to, _from, next) => {
  const authStore = useAuthStore()

  // Restore session from localStorage if needed (once)
  if (!authStore.isReady) {
    try {
      if (authStore.accessToken && !authStore.user) {
        await authStore.fetchUser()
      }
    } catch { /* token expired */ }
    authStore.isReady = true
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'Login', query: { redirect: to.fullPath } })
    return
  }

  if (to.meta.role && authStore.user?.role !== to.meta.role && authStore.user?.role !== 'ADMIN') {
    next({ name: 'Home' })
    return
  }

  next()
})
