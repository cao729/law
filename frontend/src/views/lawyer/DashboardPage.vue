<template>
  <div class="dashboard-page">
    <!-- Welcome Banner -->
    <div class="welcome-banner">
      <div class="welcome-glow"></div>
      <div class="welcome-content">
        <div class="welcome-text">
          <h1 class="welcome-greeting">{{ greeting }}，{{ lawyerName }}</h1>
          <p class="welcome-meta">{{ todayDate }} · 律智云 AI 引擎已就绪，为您监控 {{ dataCards[0].value }} 个在办案件</p>
        </div>
        <div class="welcome-actions">
          <el-button type="primary" size="large" @click="$router.push('/lawyer/cases')">
            <el-icon><Plus /></el-icon> 新建案件
          </el-button>
        </div>
      </div>
    </div>

    <!-- Stat Cards -->
    <el-row :gutter="16" class="cards-row">
      <el-col :span="6" v-for="card in dataCards" :key="card.label">
        <div class="stat-card" :class="card.gradient" @click="$router.push(card.link)">
          <div class="stat-card-bg"></div>
          <div class="stat-card-inner">
            <div class="stat-icon-box">
              <el-icon :size="22"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ card.value }}</div>
              <div class="stat-label">{{ card.label }}</div>
            </div>
            <div class="stat-trend">
              <el-icon><TopRight /></el-icon>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- Main Content -->
    <el-row :gutter="20" class="main-row">
      <!-- Left Column -->
      <el-col :span="16">
        <!-- Recent Cases -->
        <el-card class="content-card">
          <template #header>
            <div class="card-header-row">
              <strong>近期案件</strong>
              <el-button size="small" text type="primary" @click="$router.push('/lawyer/cases')">全部 →</el-button>
            </div>
          </template>
          <el-table :data="recentCases" stripe size="small" class="clean-table">
            <el-table-column prop="case_name" label="案件名称" show-overflow-tooltip />
            <el-table-column prop="case_number" label="案号" width="140" show-overflow-tooltip />
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="row.status==='ACTIVE'?'success':row.status==='CLOSED'?'info':'warning'" size="small">
                  {{ row.status==='ACTIVE'?'在办':row.status==='CLOSED'?'已结':'归档' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="更新时间" width="110">
              <template #default="{ row }">{{ formatDate(row.updated_at) }}</template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!recentCases.length" description="暂无案件，点击上方按钮创建" :image-size="60" />
        </el-card>

        <!-- Deadlines -->
        <el-card class="content-card mt-lg">
          <template #header>
            <div class="card-header-row">
              <strong>近期到期提醒</strong>
              <el-tag v-if="deadlines.length" size="small" type="danger" effect="dark">{{ deadlines.length }} 项</el-tag>
            </div>
          </template>
          <div v-if="deadlines.length" class="deadline-list">
            <div v-for="d in deadlines" :key="d.id" class="deadline-item">
              <div class="deadline-info">
                <span class="deadline-name">{{ d.node_name }}</span>
                <span class="deadline-case">— {{ d.case_name }}</span>
              </div>
              <div class="deadline-right">
                <span class="deadline-date">{{ d.scheduled_date }}</span>
                <el-tag :type="d.urgent ? 'danger' : 'warning'" size="small" effect="dark">
                  {{ d.urgent ? '已到期' : `${d.days_left}天` }}
                </el-tag>
              </div>
            </div>
          </div>
          <el-empty v-else description="无近期到期事项" :image-size="50" />
        </el-card>
      </el-col>

      <!-- Right Column -->
      <el-col :span="8">
        <!-- Quick Actions -->
        <el-card class="content-card mt-lg">
          <template #header><strong>快捷操作</strong></template>
          <div class="quick-actions">
            <div class="quick-item" @click="$router.push('/lawyer/documents')">
              <div class="quick-icon-box doc-icon">
                <el-icon><Document /></el-icon>
              </div>
              <span>新建文书</span>
            </div>
            <div class="quick-item" @click="$router.push('/lawyer/consultations')">
              <div class="quick-icon-box consult-icon">
                <el-icon><ChatDotRound /></el-icon>
              </div>
              <span>查看咨询</span>
            </div>
            <div class="quick-item" @click="$router.push('/lawyer/knowledge')">
              <div class="quick-icon-box search-icon">
                <el-icon><Search /></el-icon>
              </div>
              <span>知识库</span>
            </div>
            <div class="quick-item" @click="$router.push('/lawyer/profile')">
              <div class="quick-icon-box profile-icon">
                <el-icon><User /></el-icon>
              </div>
              <span>编辑主页</span>
            </div>
          </div>
        </el-card>

        <!-- Notifications -->
        <el-card class="content-card mt-lg">
          <template #header>
            <div class="card-header-row">
              <strong>最新消息</strong>
              <el-badge :value="unreadCount" :hidden="!unreadCount">
                <el-button size="small" text type="primary" @click="$router.push('/lawyer/messages')">全部 →</el-button>
              </el-badge>
            </div>
          </template>
          <div v-if="recentNotifs.length" class="notif-list">
            <div v-for="n in recentNotifs" :key="n.id" class="notif-item" :class="{ unread: !n.is_read }" @click="$router.push('/lawyer/messages')">
              <span class="notif-dot" v-if="!n.is_read"></span>
              <span class="notif-title">{{ n.title }}</span>
              <span class="notif-time">{{ n.created_at?.slice(0,10) }}</span>
            </div>
          </div>
          <el-empty v-else description="暂无消息" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useLawyerStore } from '@/stores/lawyer'
import { notificationsAPI } from '@/api/modules/notifications'
import client from '@/api/client'
import {
  Folder, Document, ChatDotRound, Bell, Plus, User,
  TopRight, Search
} from '@element-plus/icons-vue'

const authStore = useAuthStore()
const lawyerStore = useLawyerStore()

const lawyerName = computed(() => lawyerStore.profile?.real_name || authStore.user?.phone || '律师')

const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 9) return '早上好'
  if (h < 12) return '上午好'
  if (h < 14) return '中午好'
  if (h < 18) return '下午好'
  return '晚上好'
})

const todayDate = computed(() => {
  const d = new Date()
  const week = ['日','一','二','三','四','五','六']
  return `${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日 星期${week[d.getDay()]}`
})

const dataCards = reactive([
  { label: '在办案件', value: 0, icon: Folder, gradient: 'grad-gold', link: '/lawyer/cases' },
  { label: '待审核文书', value: 0, icon: Document, gradient: 'grad-blue', link: '/lawyer/documents' },
  { label: '待接单咨询', value: 0, icon: ChatDotRound, gradient: 'grad-green', link: '/lawyer/consultations' },
  { label: '到期节点', value: 0, icon: Bell, gradient: 'grad-purple', link: '/lawyer/cases' },
])

const recentCases = ref<any[]>([])
const deadlines = ref<any[]>([])
const recentNotifs = ref<any[]>([])
const unreadCount = ref(0)

function formatDate(iso: string) {
  return iso?.slice(0, 10) || ''
}

onMounted(async () => {
  if (!authStore.isReady) await authStore.restoreSession()
  if (!authStore.isAuthenticated) return

  try {
    const dashRes = await client.get('/analytics/dashboard')
    const d = dashRes.data
    dataCards[0].value = d?.active_cases || 0
    dataCards[1].value = d?.draft_documents || 0
    dataCards[2].value = d?.pending_consultations || 0
    dataCards[3].value = d?.today_deadlines || 0
  } catch { /* */ }

  try { const r = await client.get('/cases/', { params: { page_size: 5 } }); recentCases.value = r.data?.items || [] } catch { recentCases.value = [] }
  try { const r = await client.get('/cases/deadlines/upcoming'); deadlines.value = r.data?.items || [] } catch { deadlines.value = [] }
  try {
    const r = await notificationsAPI.list({ page_size: 5 })
    recentNotifs.value = r.data?.items || []
    const c = await notificationsAPI.getUnreadCount()
    unreadCount.value = c.data?.unread_count || 0
  } catch { /* */ }
})
</script>

<style lang="scss" scoped>
.dashboard-page {
  padding: $spacing-lg $spacing-xl;
  max-width: 1320px;
}

// ═══════════════ Welcome Banner ═══════════════
.welcome-banner {
  position: relative;
  border-radius: 16px;
  background: linear-gradient(135deg, #111b2e 0%, #1a2744 50%, #162040 100%);
  padding: 28px 32px;
  margin-bottom: 24px;
  overflow: hidden;
}

.welcome-glow {
  position: absolute;
  top: -40px; right: -20px;
  width: 200px; height: 200px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(184,150,62,0.2) 0%, transparent 70%);
}

.welcome-content {
  position: relative;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.welcome-greeting {
  font-size: 20px; font-weight: 700; color: #fff;
  margin: 0 0 4px;
}

.welcome-meta {
  font-size: 13px; color: #7a8ba0; margin: 0;
}

// ═══════════════ Stat Cards ═══════════════
.cards-row { margin-bottom: 24px; }

.stat-card {
  position: relative;
  border-radius: 14px;
  padding: 20px;
  cursor: pointer;
  overflow: hidden;
  transition: all 0.3s ease;
  border: 1px solid rgba(255,255,255,0.06);

  &:hover {
    transform: translateY(-2px);
    .stat-trend { opacity: 1; transform: translate(0, 0); }
  }
}

.stat-card-bg {
  position: absolute; inset: 0;
  opacity: 0.85;
}

.grad-gold .stat-card-bg {
  background: linear-gradient(135deg, #1e1a0f 0%, #2a2215 100%);
  border-left: 3px solid #b8963e;
}
.grad-blue .stat-card-bg {
  background: linear-gradient(135deg, #0f1828 0%, #131d33 100%);
  border-left: 3px solid #4c6ef5;
}
.grad-green .stat-card-bg {
  background: linear-gradient(135deg, #0f1e14 0%, #122219 100%);
  border-left: 3px solid #2f9e44;
}
.grad-purple .stat-card-bg {
  background: linear-gradient(135deg, #180f24 0%, #1d142e 100%);
  border-left: 3px solid #7950f2;
}

.stat-card-inner {
  position: relative;
  display: flex;
  align-items: center;
  gap: 14px;
}

.stat-icon-box {
  width: 44px; height: 44px;
  border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  color: #fff;
}
.grad-gold .stat-icon-box { background: rgba(184,150,62,0.2); color: #d4b96a; }
.grad-blue .stat-icon-box { background: rgba(76,110,245,0.2); color: #748ffc; }
.grad-green .stat-icon-box { background: rgba(47,158,68,0.2); color: #40c057; }
.grad-purple .stat-icon-box { background: rgba(121,80,242,0.2); color: #9775fa; }

.stat-info {
  flex: 1;
  .stat-value { font-size: 28px; font-weight: 700; color: #fff; line-height: 1.1; }
  .stat-label { font-size: 12px; color: #6b7a90; margin-top: 2px; }
}

.stat-trend {
  opacity: 0.3; color: #5c6a80;
  transition: all 0.3s;
  transform: translate(4px, -4px);
}

// ═══════════════ Content Cards ═══════════════
.main-row { }

.content-card {
  // inherits global el-card styles
}

.card-header-row {
  display: flex; justify-content: space-between; align-items: center;
}

.clean-table {
  // table already styled globally
}

// ═══════════════ Quick Actions ═══════════════
.quick-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.quick-item {
  display: flex; align-items: center; gap: 10px;
  padding: 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 13px; font-weight: 500; color: #3a3a5a;

  &:hover {
    background: #f5f6fa;
  }

  .quick-icon-box {
    width: 34px; height: 34px;
    border-radius: 8px;
    display: flex; align-items: center; justify-content: center;
  }
  .doc-icon { background: #e8f0ff; color: #4c6ef5; }
  .consult-icon { background: #e8f8e8; color: #2f9e44; }
  .search-icon { background: #fff3e0; color: #e67700; }
  .profile-icon { background: #f3e8ff; color: #7950f2; }
}

// ═══════════════ Deadlines ═══════════════
.deadline-list { }
.deadline-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 0; border-bottom: 1px solid #f0f0f5;
  &:last-child { border-bottom: none; }

  .deadline-info {
    .deadline-name { font-weight: 600; font-size: 13px; }
    .deadline-case { font-size: 12px; color: #8a8aa0; margin-left: 4px; }
  }
  .deadline-right {
    display: flex; align-items: center; gap: 10px;
    .deadline-date { font-size: 12px; color: #8a8aa0; }
  }
}

// ═══════════════ Notifications ═══════════════
.notif-list { }
.notif-item {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 0; border-bottom: 1px solid #f0f0f5;
  cursor: pointer; font-size: 13px;
  &:last-child { border-bottom: none; }
  &.unread { font-weight: 600; }
  .notif-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: #e03131; flex-shrink: 0;
  }
  .notif-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .notif-time { font-size: 11px; color: #8a8aa0; flex-shrink: 0; }
}

.mt-lg { margin-top: 20px; }
</style>
