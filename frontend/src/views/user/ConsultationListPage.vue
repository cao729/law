<template>
  <div class="page-container">
    <div class="page-header">
      <h2>我的咨询</h2>
      <el-button type="primary" @click="openBooking()">发起新咨询</el-button>
    </div>

    <el-tabs v-model="activeTab" @tab-change="fetchList">
      <el-tab-pane label="全部" name="" />
      <el-tab-pane label="待确认" name="PENDING_CONFIRM" />
      <el-tab-pane label="进行中" name="ONGOING" />
      <el-tab-pane label="已完成" name="COMPLETED" />
    </el-tabs>

    <el-card>
      <div v-if="bookings.length === 0 && !loading">
        <el-empty description="暂无咨询记录">
          <el-button type="primary" @click="openBooking()">发起第一次咨询</el-button>
        </el-empty>
      </div>

      <div v-for="b in bookings" :key="b.id" class="booking-card">
        <div class="booking-main">
          <el-avatar :size="48" icon="UserFilled" />
          <div class="booking-info">
            <div class="booking-lawyer">{{ b.lawyer_name || '律师 #' + b.lawyer_id }}</div>
            <div class="booking-meta">
              <el-tag :type="b.type === 'PHONE' ? 'warning' : 'info'" size="small">{{ b.type === 'TEXT' ? '图文咨询' : '电话咨询' }}</el-tag>
              <span>{{ b.desired_time?.slice(0, 16).replace('T', ' ') || '待定' }}</span>
              <span v-if="b.privacy_number">隐私号: {{ b.privacy_number }}</span>
            </div>
          </div>
        </div>
        <div class="booking-status">
          <el-tag :type="b.status === 'COMPLETED' ? 'success' : b.status === 'ONGOING' ? 'warning' : 'info'" size="small">
            {{ statusLabel(b.status) }}
          </el-tag>
        </div>
        <div class="booking-actions">
          <el-button v-if="b.status === 'ONGOING'||b.status === 'PENDING_CONFIRM'" link type="warning" size="small" @click="openChat(b)">讨论</el-button>
          <el-button v-if="b.status === 'ONGOING'" link type="success" size="small" @click="completeBooking(b.id)">确认完成</el-button>
          <el-button v-if="b.status === 'COMPLETED' && !b.has_review" link type="primary" size="small" @click="openReview(b)">去评价</el-button>
          <el-button v-if="b.status === 'PENDING_CONFIRM'" link type="danger" size="small" @click="cancelBooking(b.id)">取消</el-button>
        </div>
      </div>
    </el-card>

    <!-- Booking Dialog -->
    <el-dialog v-model="showBooking" title="发起咨询预约" width="480px">
      <el-form :model="bookingForm" label-width="80px">
        <el-form-item label="咨询律师" required>
          <el-select v-model="bookingForm.lawyer_id" filterable placeholder="选择律师" style="width:100%">
            <el-option v-for="l in lawyerOptions" :key="l.id" :label="l.real_name + ' · ' + (l.specialties||[]).slice(0,2).join('/')" :value="l.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="期望时间">
          <el-date-picker v-model="bookingForm.desired_time" type="datetime" placeholder="选择时间" style="width:100%" />
        </el-form-item>
        <el-form-item label="问题描述">
          <el-input v-model="bookingForm.description" type="textarea" :rows="3" placeholder="简要描述您的法律问题" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showBooking = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleBooking">提交预约</el-button>
      </template>
    </el-dialog>

    <!-- Chat Dialog -->
    <el-dialog v-model="showChat" :title="'咨询讨论 #' + chatBookingId" width="550px">
      <div class="chat-box" ref="chatBox">
        <div v-for="msg in chatMessages" :key="msg.id" class="chat-msg" :class="{ mine: msg.user_id === myUserId }">
          <small class="chat-user">{{ msg.user_phone || '用户#' + msg.user_id }}</small>
          <div class="chat-content">{{ msg.content }}</div>
          <small class="chat-time">{{ msg.created_at?.slice(11,16) }}</small>
        </div>
        <el-empty v-if="!chatMessages.length" description="暂无消息，发送第一条消息开始讨论" :image-size="40" />
      </div>
      <div class="chat-input-row">
        <el-input v-model="chatInput" placeholder="输入消息..." @keyup.enter="sendChat" />
        <el-button type="primary" size="small" @click="sendChat" :disabled="!chatInput.trim()">发送</el-button>
      </div>
    </el-dialog>

    <!-- Review Dialog -->
    <el-dialog v-model="showReview" title="评价律师" width="420px">
      <el-form :model="reviewForm" label-width="80px">
        <el-form-item label="专业能力"><el-rate v-model="reviewForm.rating_professional" /></el-form-item>
        <el-form-item label="响应速度"><el-rate v-model="reviewForm.rating_speed" /></el-form-item>
        <el-form-item label="服务态度"><el-rate v-model="reviewForm.rating_attitude" /></el-form-item>
        <el-form-item label="评价内容"><el-input v-model="reviewForm.comment" type="textarea" :rows="3" placeholder="分享您的咨询体验" /></el-form-item>
        <el-form-item label="匿名评价"><el-switch v-model="reviewForm.is_anonymous" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showReview = false">跳过</el-button>
        <el-button type="primary" :loading="reviewing" @click="handleReview">提交评价</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import client from '@/api/client'

const route = useRoute()
const loading = ref(false)
const submitting = ref(false)
const activeTab = ref('')
const bookings = ref<any[]>([])
const showBooking = ref(false)
const showReview = ref(false)
const reviewing = ref(false)
const reviewTargetId = ref(0)
const lawyerOptions = ref<any[]>([])

const bookingForm = reactive({
  lawyer_id: 0, type: 'TEXT', desired_time: '', description: '',
})

const reviewForm = reactive({
  booking_id: 0, lawyer_id: 0, rating_professional: 5, rating_speed: 5, rating_attitude: 5,
  comment: '', is_anonymous: false,
})

// Chat
const showChat = ref(false)
const chatBookingId = ref(0)
const chatMessages = ref<any[]>([])
const chatInput = ref('')
const chatBox = ref<HTMLDivElement>()
const myUserId = ref(0)

async function openChat(b: any) {
  chatBookingId.value = b.id
  showChat.value = true
  try { const me = await client.get('/auth/me'); myUserId.value = me.data.id } catch { /* */ }
  await fetchChatMessages()
}

async function fetchChatMessages() {
  try {
    const res = await client.get(`/consultation/bookings/${chatBookingId.value}/discussions`)
    chatMessages.value = res.data?.items || []
    nextTick(() => { if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight })
  } catch { chatMessages.value = [] }
}

async function sendChat() {
  if (!chatInput.value.trim()) return
  await client.post(`/consultation/bookings/${chatBookingId.value}/discussions`, { content: chatInput.value })
  chatInput.value = ''
  await fetchChatMessages()
}

function statusLabel(s: string) {
  return { PENDING_CONFIRM: '待确认', ONGOING: '进行中', COMPLETED: '已完成', CANCELED: '已取消' }[s] || s
}

async function fetchLawyers() {
  try {
    const res = await client.get('/lawyers')
    lawyerOptions.value = res.data?.items || []
  } catch { lawyerOptions.value = [] }
}

async function fetchList() {
  loading.value = true
  try {
    const params: any = { page_size: 100 }
    if (activeTab.value) params.status = activeTab.value
    const res = await client.get('/consultation/bookings', { params })
    const items = res.data.items || []
    // Enrich with lawyer names
    const lMap: Record<number, string> = {}
    lawyerOptions.value.forEach((l: any) => { lMap[l.id] = l.real_name })
    items.forEach((b: any) => { b.lawyer_name = lMap[b.lawyer_id] || '' })
    bookings.value = items
  } finally { loading.value = false }
}

async function handleBooking() {
  if (!bookingForm.lawyer_id) { ElMessage.warning('请选择律师'); return }
  submitting.value = true
  try {
    await client.post('/consultation/bookings', {
      lawyer_id: bookingForm.lawyer_id,
      type: bookingForm.type,
      desired_time: bookingForm.desired_time ? new Date(bookingForm.desired_time).toISOString() : null,
      description: bookingForm.description,
    })
    ElMessage.success('预约已提交，等待律师确认')
    showBooking.value = false
    await fetchList()
  } finally { submitting.value = false }
}

async function completeBooking(id: number) {
  await client.put(`/consultation/bookings/${id}/complete`)
  ElMessage.success('咨询已完成')
  await fetchList()
}

async function cancelBooking(id: number) {
  await client.put(`/consultation/bookings/${id}/cancel`, {})
  ElMessage.success('已取消')
  await fetchList()
}

function openBooking(lawyerId?: number) {
  bookingForm.lawyer_id = lawyerId || Number(route.query.lawyer_id) || 0
  bookingForm.type = 'TEXT'
  bookingForm.desired_time = ''
  bookingForm.description = ''
  showBooking.value = true
}

function openReview(b: any) {
  reviewTargetId.value = b.id
  reviewForm.booking_id = b.id
  reviewForm.lawyer_id = b.lawyer_id
  reviewForm.rating_professional = 5
  reviewForm.rating_speed = 5
  reviewForm.rating_attitude = 5
  reviewForm.comment = ''
  reviewForm.is_anonymous = false
  showReview.value = true
}

async function handleReview() {
  reviewing.value = true
  try {
    await client.post('/reviews/', { ...reviewForm, booking_id: reviewTargetId.value })
    ElMessage.success('评价成功，感谢您的反馈！')
    showReview.value = false
    await fetchList()
  } finally { reviewing.value = false }
}

onMounted(async () => {
  await fetchLawyers()
  await fetchList()
  const lid = Number(route.query.lawyer_id)
  if (lid) openBooking(lid)
})
</script>

<style lang="scss" scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-lg; }
.booking-card { display:flex; align-items:center; gap:$spacing-md; padding:$spacing-md 0; border-bottom:1px solid $border-color; }
.booking-main { display:flex; align-items:center; gap:$spacing-md; flex:1; }
.booking-lawyer { font-weight:600; font-size:$font-size-md; }
.booking-meta { display:flex; gap:$spacing-sm; color:$text-secondary; font-size:$font-size-sm; margin-top:4px; }
.booking-actions { display:flex; gap:$spacing-sm; }
.chat-box { max-height: 350px; overflow-y: auto; padding: 8px; background: #f9f9f9; border-radius: 8px; margin-bottom: 12px; }
.chat-msg { margin-bottom: 10px; padding: 6px 10px; background: #fff; border-radius: 8px; max-width: 80%; }
.chat-msg.mine { margin-left: auto; background: #e8f4ff; }
.chat-user { color: #999; }
.chat-content { margin: 2px 0; font-size: 14px; }
.chat-time { color: #ccc; float: right; }
.chat-input-row { display: flex; gap: 8px; }
</style>
