<template>
  <div class="page-container">
    <div class="page-header">
      <h2>团队协作</h2>
      <el-button type="primary" @click="showTaskDialog = true"><el-icon><Plus /></el-icon> 指派任务</el-button>
    </div>

    <el-row :gutter="20">
      <!-- Firm Members -->
      <el-col :span="8">
        <el-card>
          <template #header>
            <div class="section-header">
              <strong>团队成员</strong>
              <div>
                <el-tag size="small" v-if="firm">{{ firm.name }}</el-tag>
                <el-tag size="small" type="success" v-if="sharedPlan" class="ml-sm">{{ sharedPlan }}</el-tag>
              </div>
            </div>
          </template>
          <div v-if="!firm" class="empty-hint">
            <el-empty description="暂未加入律所，请在个人设置中设置执业类型和所属律所" :image-size="80" />
          </div>
          <div v-else>
            <div v-for="m in members" :key="m.id" class="member-item">
              <div class="member-info">
                <el-avatar :size="32">{{ m.real_name?.[0] || '?' }}</el-avatar>
                <div class="member-detail">
                  <span class="member-name">{{ m.real_name || '未认证' }}</span>
                  <span class="member-role">{{ m.specialties?.join('、') || '律师' }}</span>
                </div>
              </div>
              <el-tag :type="m.verify_status === 'APPROVED' ? 'success' : 'warning'" size="small">
                {{ m.verify_status === 'APPROVED' ? '已认证' : '待审核' }}
              </el-tag>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- Tasks -->
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="section-header">
              <strong>任务列表</strong>
              <el-select v-model="taskFilter" placeholder="状态" size="small" style="width:120px" @change="fetchTasks" clearable>
                <el-option label="全部" value="" />
                <el-option label="待开始" value="TODO" />
                <el-option label="进行中" value="IN_PROGRESS" />
                <el-option label="已提交审核" value="SUBMITTED" />
                <el-option label="已完成" value="DONE" />
              </el-select>
            </div>
          </template>
          <el-table :data="tasks" stripe size="small" v-loading="loadingTasks">
            <el-table-column prop="title" label="任务" min-width="140" show-overflow-tooltip />
            <el-table-column label="来自" width="80">
              <template #default="{ row }">{{ row.assigner_id === myUserId ? '我' : row.assigner_name }}</template>
            </el-table-column>
            <el-table-column label="负责人" width="80">
              <template #default="{ row }">{{ row.assignee_id === myUserId ? '我' : row.assignee_name }}</template>
            </el-table-column>
            <el-table-column label="进度" width="140">
              <template #default="{ row }">
                <el-tag :type="row.status==='DONE'?'success':row.status==='SUBMITTED'?'primary':row.status==='IN_PROGRESS'?'warning':'info'" size="small">
                  {{ row.status==='TODO'?'待开始':row.status==='SUBMITTED'?'已提交审核':row.status==='IN_PROGRESS'?'进行中':'已完成' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="200">
              <template #default="{ row }">
                <template v-if="row.assignee_id === myUserId">
                  <el-button v-if="row.status==='TODO'" link type="primary" size="small" @click="updateStatus(row, 'IN_PROGRESS')">确认收到</el-button>
                  <el-button v-if="row.status==='IN_PROGRESS'" link type="success" size="small" @click="openSubmitDialog(row)">提交</el-button>
                </template>
                <template v-if="row.assigner_id === myUserId && row.status === 'SUBMITTED'">
                  <el-button link type="success" size="small" @click="updateStatus(row, 'DONE')">确认完成</el-button>
                </template>
                <el-button v-if="row.status==='SUBMITTED'||row.status==='DONE'" link type="primary" size="small" @click="viewSubmission(row)">查看提交</el-button>
                <el-button link type="warning" size="small" @click="openTaskChat(row)">讨论</el-button>
              </template>
            </el-table-column>
            <el-table-column prop="deadline" label="截止" width="95">
              <template #default="{ row }">{{ row.deadline?.slice(0, 10) || '-' }}</template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!loadingTasks && !tasks.length" description="暂无任务" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Assign Task Dialog -->
    <el-dialog v-model="showTaskDialog" title="指派任务" width="480px">
      <el-form :model="taskForm" label-width="80px">
        <el-form-item label="任务标题" required>
          <el-input v-model="taskForm.title" placeholder="如：起草起诉状" />
        </el-form-item>
        <el-form-item label="关联案件" required>
          <el-select v-model="taskForm.case_id" placeholder="选择案件" style="width:100%" filterable>
            <el-option v-for="c in myCases" :key="c.id" :label="c.case_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="指派给" required>
          <el-select v-model="taskForm.assignee_id" placeholder="选择成员" style="width:100%">
            <el-option v-for="m in approvedMembers" :key="m.id" :label="(m.real_name || m.phone || '成员#'+m.user_id)" :value="m.user_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="截止日期">
          <el-date-picker v-model="taskForm.deadline" type="date" placeholder="选择日期" value-format="YYYY-MM-DD" style="width:100%" />
        </el-form-item>
        <el-form-item label="任务描述">
          <el-input v-model="taskForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTaskDialog = false">取消</el-button>
        <el-button type="primary" :loading="creatingTask" @click="handleCreateTask">指派</el-button>
      </template>
    </el-dialog>

    <!-- Task Discussion Dialog -->
    <el-dialog v-model="showTaskChat" :title="'任务讨论 #' + taskChatId" width="500px">
      <div class="chat-box" ref="chatBox">
        <div v-for="msg in chatMessages" :key="msg.id" class="chat-msg" :class="{ mine: msg.user_id === myUserId }">
          <small class="chat-user">{{ msg.user_name || '#' + msg.user_id }}</small>
          <div class="chat-content">{{ msg.content?.replace(/\[task:\d+\]\s*/, '') }}</div>
        </div>
        <el-empty v-if="!chatMessages.length" description="暂无讨论" :image-size="40" />
      </div>
      <div class="chat-input-row">
        <el-input v-model="chatInput" placeholder="输入消息..." @keyup.enter="sendTaskChat" size="small" />
        <el-button type="primary" size="small" @click="sendTaskChat">发送</el-button>
      </div>
    </el-dialog>
    <!-- Submit Task Dialog -->
    <el-dialog v-model="showSubmitDialog" title="提交任务" width="480px">
      <el-form label-width="80px">
        <el-form-item label="提交备注">
          <el-input v-model="submitForm.note" type="textarea" :rows="4" placeholder="描述完成情况..." />
        </el-form-item>
        <el-form-item label="上传文件">
          <input type="file" ref="submitFileInput" style="display:none" @change="uploadSubmitFile" />
          <el-button size="small" @click="($refs.submitFileInput as HTMLInputElement).click()" :loading="submitUploading">
            选择文件
          </el-button>
          <span v-if="submitForm.file_name" class="ml-sm">{{ submitForm.file_name }}</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showSubmitDialog = false">取消</el-button>
        <el-button type="primary" @click="doSubmit">确认提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import client from '@/api/client'
import { lawyersAPI } from '@/api/modules/lawyers'
import { useAuthStore } from '@/stores/auth'

const firm = ref<any>(null)
const members = ref<any[]>([])
const sharedPlan = ref('')
const tasks = ref<any[]>([])
const myCases = ref<any[]>([])
const loadingTasks = ref(false)
const creatingTask = ref(false)
const showTaskDialog = ref(false)
const taskFilter = ref('')

const taskForm = reactive({
  title: '', case_id: null as number | null, assignee_id: null as number | null,
  deadline: '', description: '',
})

const approvedMembers = computed(() => members.value.filter(m => m.verify_status === 'APPROVED'))

async function fetchTeamData() {
  try {
    const res = await client.get('/lawyers/firm/members')
    const data = res.data
    if (data?.firm_id) {
      firm.value = { id: data.firm_id, name: data.firm_name }
      members.value = data.members || []
    } else {
      firm.value = null
      members.value = []
    }
  } catch { firm.value = null; members.value = [] }
  try {
    const subRes = await client.get('/orders/subscription')
    if (subRes.data?.has_subscription) {
      sharedPlan.value = subRes.data.plan_name
    }
  } catch { sharedPlan.value = '' }
}

async function fetchTasks() {
  loadingTasks.value = true
  try {
    const params: any = {}
    if (taskFilter.value) params.status = taskFilter.value
    const res = await client.get('/teams/tasks', { params })
    tasks.value = res.data?.items || []
  } finally { loadingTasks.value = false }
}

async function fetchMyCases() {
  const res = await client.get('/cases/')
  myCases.value = res.data?.items || []
}

const myUserId = ref(0)
const showTaskChat = ref(false)
const taskChatId = ref(0)
const taskChatCaseId = ref(0)
const chatMessages = ref<any[]>([])
const chatInput = ref('')
const chatBox = ref<HTMLDivElement>()

async function updateStatus(row: any, newStatus?: string) {
  const status = newStatus || row.status
  await client.put(`/teams/tasks/${row.id}/status`, { status })
  row.status = status
  ElMessage.success(status === 'DONE' ? '已提交，指派律师已收到通知' : '状态已更新')
  await fetchTasks()
}

const showSubmitDialog = ref(false)
const submitForm = reactive({ note: '', file_url: '', file_name: '' })
const submitTaskId = ref(0)
const submitRow = ref<any>(null)
const submitUploading = ref(false)

function openSubmitDialog(row: any) {
  submitTaskId.value = row.id
  submitRow.value = row
  submitForm.note = ''
  submitForm.file_url = ''
  submitForm.file_name = ''
  showSubmitDialog.value = true
}

async function uploadSubmitFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  submitUploading.value = true
  const formData = new FormData()
  formData.append('file', file)
  const token = localStorage.getItem('access_token')
  try {
    const res = await fetch('/api/v1/upload', { method: 'POST', headers: token ? { Authorization:'Bearer '+token } : {}, body: formData })
    const json = await res.json()
    if (json?.data?.url) {
      submitForm.file_url = json.data.url
      submitForm.file_name = file.name
      ElMessage.success('文件已上传')
    }
  } catch { ElMessage.error('上传失败') }
  finally { submitUploading.value = false }
}

async function doSubmit() {
  if (!submitForm.note && !submitForm.file_url) { ElMessage.warning('请填写备注或上传文件'); return }
  const note = submitForm.note + (submitForm.file_url ? ` [附件: ${submitForm.file_name} ${submitForm.file_url}]` : '')
  await client.put(`/teams/tasks/${submitTaskId.value}/status`, { status: 'SUBMITTED', note })
  if (submitRow.value) submitRow.value.status = 'SUBMITTED'
  ElMessage.success('已提交等待审核，指派律师已收到通知')
  showSubmitDialog.value = false
  await fetchTasks()
}

function viewSubmission(row: any) {
  let text = (row.description || '无提交内容').replace(/\n/g, '<br/>')
  // Make /uploads/ URLs into clickable links
  text = text.replace(/(\/uploads\/[\w.\-]+)/g, '<br/>📎 <a href="$1" target="_blank">点击查看文件</a>')
  ElMessageBox.alert(text, '提交详情', { dangerouslyUseHTMLString: true, confirmButtonText: '关闭' })
}

async function openTaskChat(row: any) {
  taskChatId.value = row.id
  taskChatCaseId.value = row.case_id
  showTaskChat.value = true
  await fetchChatMessages()
}

async function fetchChatMessages() {
  try {
    const res = await client.get('/teams/discussions', { params: { case_id: taskChatCaseId.value } })
    chatMessages.value = (res.data?.items || []).filter((m: any) =>
      m.content?.includes(`[task:${taskChatId.value}]`)
    )
    nextTick(() => { if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight })
  } catch { chatMessages.value = [] }
}

async function sendTaskChat() {
  if (!chatInput.value.trim()) return
  await client.post('/teams/discussions', {
    case_id: taskChatCaseId.value,
    content: `[task:${taskChatId.value}] ${chatInput.value}`,
  })
  chatInput.value = ''
  await fetchChatMessages()
}

async function handleCreateTask() {
  if (!taskForm.title || !taskForm.case_id || !taskForm.assignee_id) {
    ElMessage.warning('请填写必填项'); return
  }
  creatingTask.value = true
  try {
    await client.post('/teams/tasks', { ...taskForm })
    ElMessage.success('任务已指派')
    showTaskDialog.value = false
    await fetchTasks()
  } finally { creatingTask.value = false }
}

async function approveMember(memberId: number, approve: boolean) {
  await lawyersAPI.approveMember(memberId, approve)
  ElMessage.success(approve ? '已通过' : '已拒绝')
  await fetchTeamData()
}

function statusPercent(status: string) { return { TODO: 0, IN_PROGRESS: 50, SUBMITTED: 80, DONE: 100 }[status] || 0 }

onMounted(async () => {
  const authStore = useAuthStore()
  if (!authStore.isReady) await authStore.restoreSession()
  if (!authStore.isAuthenticated) return
  try { const me = await client.get('/auth/me'); myUserId.value = me.data.id } catch { /* */ }
  fetchTeamData()
  fetchTasks()
  fetchMyCases()
})
</script>

<style lang="scss" scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-lg; }
.section-header { display: flex; justify-content: space-between; align-items: center; }

.member-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: $spacing-sm 0; border-bottom: 1px solid $border-color;
}
.member-info { display: flex; align-items: center; gap: $spacing-sm; }
.member-detail { display: flex; flex-direction: column; }
.member-name { font-weight: 600; font-size: $font-size-sm; }
.member-role { font-size: $font-size-xs; color: $text-secondary; }

.empty-hint { display: flex; flex-direction: column; align-items: center; gap: $spacing-md; padding: $spacing-lg 0; }

.mt-lg { margin-top: $spacing-lg; }
</style>
