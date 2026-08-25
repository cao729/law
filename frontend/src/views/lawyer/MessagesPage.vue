<template>
  <div class="messages-page">
    <div class="messages-header">
      <h2>消息中心</h2>
      <el-button size="small" @click="markAllRead">全部标为已读</el-button>
    </div>

    <el-tabs v-model="activeTab" @tab-change="onTabChange">
      <el-tab-pane label="全部" name="" />
      <el-tab-pane label="咨询提醒" name="CONSULTATION_NEW" />
      <el-tab-pane label="支付通知" name="PAYMENT_RECEIVED" />
      <el-tab-pane label="法规更新" name="LAW_UPDATE" />
      <el-tab-pane label="期限提醒" name="DEADLINE_REMINDER" />
    </el-tabs>

    <el-card>
      <div v-if="notifications.length === 0 && !loading">
        <el-empty description="暂无消息" />
      </div>

      <div v-else class="notification-list">
        <div
          v-for="n in notifications"
          :key="n.id"
          class="notification-item"
          :class="{ unread: !n.is_read }"
          @click="openDetail(n)"
        >
          <div class="notif-left">
            <el-icon :size="20" class="notif-icon" :color="n.is_read ? '#999' : '#1a73e8'">
              <Bell />
            </el-icon>
            <div class="notif-body">
              <div class="notif-title">
                <span>{{ n.title }}</span>
                <el-tag v-if="!n.is_read" size="small" type="primary" class="ml-sm">新</el-tag>
              </div>
              <div class="notif-content">{{ n.content }}</div>
              <div class="notif-time">{{ formatTime(n.created_at) }}</div>
            </div>
          </div>
          <el-button
            v-if="!n.is_read"
            link
            size="small"
            type="primary"
            @click.stop="markOneRead(n.id)"
          >
            标为已读
          </el-button>
        </div>
      </div>

      <!-- Pagination -->
      <div class="pagination-wrap" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="fetchNotifications"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Bell } from '@element-plus/icons-vue'
import { notificationsAPI } from '@/api/modules/notifications'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const loading = ref(false)
const activeTab = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const notifications = ref<any[]>([])

function formatTime(iso: string) {
  if (!iso) return ''
  return iso.slice(0, 16).replace('T', ' ')
}

async function fetchNotifications() {
  loading.value = true
  try {
    const params: any = { page: page.value, page_size: pageSize.value }
    if (activeTab.value) params.type = activeTab.value
    const res = await notificationsAPI.list(params)
    notifications.value = res.data.items
    total.value = res.data.total
  } finally {
    loading.value = false
  }
}

function onTabChange() {
  page.value = 1
  fetchNotifications()
}

async function markOneRead(id: number) {
  await notificationsAPI.markRead(id)
  const n = notifications.value.find(x => x.id === id)
  if (n) n.is_read = true
  authStore.fetchUnreadCount()
}

async function markAllRead() {
  try {
    await notificationsAPI.markAllRead()
    notifications.value.forEach(n => n.is_read = true)
    authStore.fetchUnreadCount()
    ElMessage.success('全部已读')
  } catch { /* handled */ }
}

function openDetail(n: any) {
  // Navigate to related resource
  markOneRead(n.id)
  if (n.related_type === 'case' && n.related_id) {
    // router.push(`/lawyer/cases/${n.related_id}`)
  } else if (n.related_type === 'consultation' && n.related_id) {
    // router.push(`/lawyer/consultations`)
  }
  ElMessage.info(n.content)
}

onMounted(fetchNotifications)
</script>

<style lang="scss" scoped>
.messages-header {
  display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-md;
  h2 { margin: 0; }
}

.notification-list {  }

.notification-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: $spacing-md; border-bottom: 1px solid $border-color; cursor: pointer;
  transition: background 0.2s;
  &:hover { background: #f0f7ff; }
  &.unread { background: #f0f7ff; }
  .notif-left { display: flex; gap: $spacing-md; align-items: flex-start; }
  .notif-icon { margin-top: 2px; }
  .notif-body { flex: 1; }
  .notif-title { font-weight: 600; font-size: $font-size-base; margin-bottom: 4px; }
  .notif-content { font-size: $font-size-sm; color: $text-secondary; margin-bottom: 4px; }
  .notif-time { font-size: $font-size-xs; color: $text-disabled; }
}

.ml-sm { margin-left: $spacing-sm; }
.pagination-wrap { display: flex; justify-content: center; margin-top: $spacing-lg; }
</style>
