<template>
  <div class="page-container">
    <h2>咨询工单</h2>
    <el-tabs v-model="activeTab" @tab-change="fetchBookings">
      <el-tab-pane label="待确认" name="PENDING_CONFIRM" />
      <el-tab-pane label="进行中" name="ONGOING" />
      <el-tab-pane label="已完成" name="COMPLETED" />
    </el-tabs>
    <el-card>
      <el-table :data="bookings" stripe v-loading="loading">
        <el-table-column prop="id" label="编号" width="80" />
        <el-table-column prop="type" label="类型" width="80">
          <template #default="{row}">{{ row.type==='TEXT'?'图文':'电话' }}</template>
        </el-table-column>
        <el-table-column label="用户" width="130">
          <template #default="{row}">{{ row.user_phone || '用户#' + row.user_id }}</template>
        </el-table-column>
        <el-table-column prop="description" label="问题描述" min-width="150" show-overflow-tooltip />
        <el-table-column prop="desired_time" label="期望时间" width="160">
          <template #default="{row}">{{ row.desired_time?.slice(0,16).replace('T',' ') }}</template>
        </el-table-column>
        <el-table-column prop="privacy_number" label="隐私号" width="120" />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{row}">
            <el-tag :type="row.status==='COMPLETED'?'success':row.status==='ONGOING'?'warning':'info'" size="small">
              {{ row.status==='PENDING_CONFIRM'?'待确认':row.status==='ONGOING'?'进行中':'已完成' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{row}">
            <el-button v-if="row.status==='PENDING_CONFIRM'" link type="primary" size="small" @click="confirm(row.id)">确认</el-button>
            <el-button v-if="row.status==='ONGOING'" link type="success" size="small" @click="complete(row.id)">完成</el-button>
            <el-button v-if="row.status==='ONGOING'||row.status==='PENDING_CONFIRM'" link type="warning" size="small" @click="openChat(row)">讨论</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !bookings.length" description="暂无咨询工单" />
    </el-card>

    <!-- Discussion Dialog -->
    <el-dialog v-model="showChat" :title="'咨询讨论 #' + chatBookingId" width="550px">
      <div class="chat-box" ref="chatBox">
        <div v-for="msg in chatMessages" :key="msg.id" class="chat-msg" :class="{ mine: msg.user_id === myUserId }">
          <small class="chat-user">{{ msg.user_phone || '用户#' + msg.user_id }}</small>
          <div class="chat-content">{{ msg.content }}</div>
          <small class="chat-time">{{ msg.created_at?.slice(11,16) }}</small>
        </div>
      </div>
      <div class="chat-input-row">
        <el-input v-model="chatInput" placeholder="输入消息..." @keyup.enter="sendChat" />
        <el-button type="primary" size="small" @click="sendChat" :disabled="!chatInput.trim()">发送</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import client from '@/api/client'

const activeTab = ref('PENDING_CONFIRM')
const loading = ref(false)
const bookings = ref<any[]>([])
const showChat = ref(false)
const chatBookingId = ref(0)
const chatMessages = ref<any[]>([])
const chatInput = ref('')
const chatBox = ref<HTMLDivElement>()
const myUserId = ref(0)

async function fetchBookings() {
  loading.value = true
  try {
    const res = await client.get('/consultation/bookings', { params: { status: activeTab.value, page_size: 100 } })
    bookings.value = res.data.items || []
  } finally { loading.value = false }
}

async function confirm(id: number) {
  await client.put(`/consultation/bookings/${id}/confirm`)
  ElMessage.success('已确认')
  await fetchBookings()
}

async function complete(id: number) {
  await client.put(`/consultation/bookings/${id}/complete`)
  ElMessage.success('已完成')
  await fetchBookings()
}

async function openChat(row: any) {
  chatBookingId.value = row.id
  showChat.value = true
  await fetchMessages()
  // Also get current user id
  try {
    const me = await client.get('/auth/me')
    myUserId.value = me.data.id
  } catch { /* */ }
}

async function fetchMessages() {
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
  await fetchMessages()
}

onMounted(fetchBookings)
</script>

<style lang="scss" scoped>
.chat-box { max-height: 350px; overflow-y: auto; padding: 8px; background: #f9f9f9; border-radius: 8px; margin-bottom: 12px; }
.chat-msg { margin-bottom: 10px; padding: 6px 10px; background: #fff; border-radius: 8px; max-width: 80%; }
.chat-msg.mine { margin-left: auto; background: #e8f4ff; }
.chat-user { color: #999; }
.chat-content { margin: 2px 0; font-size: 14px; }
.chat-time { color: #ccc; float: right; }
.chat-input-row { display: flex; gap: 8px; }
</style>
