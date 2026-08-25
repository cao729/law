<template>
  <div class="case-detail" v-loading="loading">
    <el-page-header @back="$router.push('/lawyer/cases')" :content="caseData.case_name || '案件详情'" />

    <el-row :gutter="20" class="mt-lg">
      <el-col :span="16">
        <el-card class="mb-lg">
          <template #header>
            <div class="card-header">
              <strong>案件信息</strong>
              <el-select
                v-model="caseData.status"
                size="small" style="width:100px"
                :disabled="!caseData.is_owner"
                @change="updateStatus"
              >
                <el-option label="在办" value="ACTIVE" />
                <el-option label="已结" value="CLOSED" />
                <el-option label="归档" value="ARCHIVED" />
              </el-select>
            </div>
          </template>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="案件名称">{{ caseData.case_name }}</el-descriptions-item>
            <el-descriptions-item label="案由">{{ caseData.cause_of_action }}</el-descriptions-item>
            <el-descriptions-item label="当事人">{{ caseData.client_name }}</el-descriptions-item>
            <el-descriptions-item label="对方当事人">{{ caseData.opponent_name }}</el-descriptions-item>
            <el-descriptions-item label="对方律师">{{ caseData.opponent_lawyer || '-' }}</el-descriptions-item>
            <el-descriptions-item label="受理法院">{{ caseData.court }}</el-descriptions-item>
            <el-descriptions-item label="案号">{{ caseData.case_number || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="caseData.status==='ACTIVE'?'success':caseData.status==='CLOSED'?'info':'warning'" size="small">
                {{ caseData.status==='ACTIVE'?'在办':caseData.status==='CLOSED'?'已结':'归档' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="判决签收日">{{ caseData.judgment_date || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- Timeline -->
        <el-card class="mb-lg">
          <template #header>
            <div class="card-header">
              <strong>时间线</strong>
              <el-button v-if="caseData.is_owner" size="small" @click="addTimelineNode">+ 添加节点</el-button>
            </div>
          </template>
          <el-timeline v-if="caseData.timeline?.length">
            <el-timeline-item
              v-for="node in caseData.timeline" :key="node.id"
              :timestamp="node.scheduled_date"
              :color="node.actual_date ? '#52c41a' : '#faad14'"
              placement="top"
            >
              <strong>{{ node.node_name }}</strong>
              <span v-if="node.actual_date" class="ml-sm">（实际: {{ node.actual_date }}）</span>
              <el-tag v-if="node.is_auto_generated" size="small" type="info" class="ml-sm">自动</el-tag>
              <el-button v-if="caseData.is_owner" link size="small" type="primary" class="ml-sm" @click="editTimeline(node)">编辑</el-button>
              <el-button v-if="caseData.is_owner" link size="small" type="danger" class="ml-sm" @click="deleteTimeline(node)">删除</el-button>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无时间线节点" />
        </el-card>

        <!-- Discussion — FIRM_TEAM only -->
        <el-card v-if="lawyerStore.profile?.lawyer_type === 'FIRM_TEAM'">
          <template #header><strong>内部讨论</strong></template>
          <div class="discussion-list">
            <div v-for="d in discussions" :key="d.id" class="discussion-item">
              <span class="disc-author">{{ d.user_name || '#' + d.user_id }}</span>
              <span class="disc-content">{{ d.content }}</span>
              <span class="disc-time">{{ d.created_at?.slice(0,16).replace('T',' ') }}</span>
            </div>
          </div>
          <div class="disc-input">
            <el-input v-model="newMsg" placeholder="输入讨论内容..." @keyup.enter="sendMsg" />
            <el-button type="primary" size="small" class="mt-sm" @click="sendMsg">发送</el-button>
          </div>
        </el-card>
      </el-col>

      <!-- File Panel -->
      <el-col :span="8">
        <el-card>
          <template #header><strong>文件管理</strong></template>
          <input type="file" ref="fileInput" style="display:none" @change="onFileSelected" />
          <el-button v-if="caseData.is_owner" type="primary" size="small" @click="($refs.fileInput as HTMLInputElement).click()">
            <el-icon><Upload /></el-icon> 上传文件
          </el-button>
          <div class="file-list mt-md">
            <div v-for="f in caseData.files" :key="f.id" class="file-item">
              <el-icon><Document /></el-icon>
              <el-button link size="small" @click="downloadFile(f)">{{ f.file_name }}</el-button>
              <el-select v-if="caseData.is_owner" v-model="f.permission" size="small" style="width:80px" @change="changePermission(f)">
                <el-option label="所有者" value="OWNER" />
                <el-option label="编辑" value="EDIT" />
                <el-option label="只读" value="READ" />
              </el-select>
              <el-button v-if="caseData.is_owner" link size="small" type="danger" @click="deleteFile(f.id)">删除</el-button>
            </div>
            <el-empty v-if="!caseData.files?.length" description="暂无文件" :image-size="40" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Timeline Edit Dialog -->
    <el-dialog v-model="showTimelineEdit" title="编辑时间线节点" width="420px">
      <el-form :model="timelineForm" label-width="100px">
        <el-form-item label="节点名称">
          <el-input v-model="timelineForm.node_name" />
        </el-form-item>
        <el-form-item label="计划日期">
          <el-date-picker v-model="timelineForm.scheduled_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
        </el-form-item>
        <el-form-item label="实际日期">
          <el-date-picker v-model="timelineForm.actual_date" type="date" value-format="YYYY-MM-DD" style="width:100%" placeholder="留空表示未完成" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTimelineEdit=false">取消</el-button>
        <el-button type="primary" @click="saveTimeline">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Upload, Document } from '@element-plus/icons-vue'
import client from '@/api/client'
import { useLawyerStore } from '@/stores/lawyer'

const route = useRoute()
const lawyerStore = useLawyerStore()
const caseId = Number(route.params.id)
const loading = ref(false)
const caseData = reactive<any>({ timeline: [], files: [] })
const discussions = ref<any[]>([])
const newMsg = ref('')
const showTimelineEdit = ref(false)
const editingNode = ref<any>(null)

const timelineForm = reactive({ node_name: '', scheduled_date: '', actual_date: '' })

async function fetchCase() {
  loading.value = true
  try {
    const res = await client.get(`/cases/${caseId}`)
    Object.assign(caseData, res.data)
  } finally { loading.value = false }
}

async function updateStatus() {
  await client.put(`/cases/${caseId}`, { status: caseData.status })
  ElMessage.success('状态已更新')
}

async function fetchDiscussions() {
  const res = await client.get('/teams/discussions', { params: { case_id: caseId } })
  discussions.value = res.data?.items || []
}

async function sendMsg() {
  if (!newMsg.value.trim()) return
  await client.post('/teams/discussions', { case_id: caseId, content: newMsg.value })
  newMsg.value = ''
  await fetchDiscussions()
}

// ── Timeline ──
function addTimelineNode() {
  editingNode.value = null
  timelineForm.node_name = ''
  timelineForm.scheduled_date = ''
  timelineForm.actual_date = ''
  showTimelineEdit.value = true
}

function editTimeline(node: any) {
  editingNode.value = node
  timelineForm.node_name = node.node_name
  timelineForm.scheduled_date = node.scheduled_date
  timelineForm.actual_date = node.actual_date || ''
  showTimelineEdit.value = true
}

async function saveTimeline() {
  if (!timelineForm.node_name.trim() || !timelineForm.scheduled_date) {
    ElMessage.warning('请填写节点名称和计划日期')
    return
  }
  if (editingNode.value) {
    await client.put(`/cases/timeline/${editingNode.value.id}`, {
      scheduled_date: timelineForm.scheduled_date,
      actual_date: timelineForm.actual_date || undefined,
    })
    ElMessage.success('节点已更新')
  } else {
    await client.post(`/cases/${caseId}/timeline`, {
      node_name: timelineForm.node_name,
      scheduled_date: timelineForm.scheduled_date,
      actual_date: timelineForm.actual_date || undefined,
    })
    ElMessage.success('节点已创建')
  }
  showTimelineEdit.value = false
  await fetchCase()
}

async function deleteTimeline(node: any) {
  try {
    await ElMessageBox.confirm(`确定删除节点「${node.node_name}」？`, '确认删除', {
      type: 'warning',
    })
    await client.delete(`/cases/timeline/${node.id}`)
    ElMessage.success('节点已删除')
    await fetchCase()
  } catch { /* cancelled */ }
}

// ── Files ──
const fileInput = ref<HTMLInputElement>()

function downloadFile(f: any) {
  const token = localStorage.getItem('access_token')
  fetch(f.url, { headers: token ? { Authorization: 'Bearer ' + token } : {} })
    .then(r => r.blob())
    .then(blob => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = f.file_name
      a.click()
      URL.revokeObjectURL(a.href)
    })
}

async function onFileSelected(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const formData = new FormData()
  formData.append('file', file)
  const token = localStorage.getItem('access_token')
  try {
    const res = await fetch(`/api/v1/cases/${caseId}/upload`, {
      method: 'POST',
      headers: token ? { Authorization: 'Bearer ' + token } : {},
      body: formData,
    })
    const json = await res.json()
    if (json?.success) {
      ElMessage.success('上传成功')
      fetchCase()
    } else {
      ElMessage.error(json?.detail || '上传失败')
    }
  } catch {
    ElMessage.error('上传失败')
  } finally {
    input.value = '' // reset so same file can be re-uploaded
  }
}

async function changePermission(f: any) {
  // Update permission via case update endpoint
  await client.put(`/cases/${caseId}`, { file_permission: f.permission, file_id: f.id })
  ElMessage.success('权限已更新')
}

async function deleteFile(fileId: number) {
  await client.delete(`/cases/${caseId}/files/${fileId}`)
  ElMessage.success('已删除')
  await fetchCase()
}

onMounted(() => {
  fetchCase()
  if (lawyerStore.profile?.lawyer_type === 'FIRM_TEAM') fetchDiscussions()
})
</script>

<style lang="scss" scoped>
.mt-lg { margin-top: $spacing-lg; }
.mb-lg { margin-bottom: $spacing-lg; }
.mt-md { margin-top: $spacing-md; }
.mt-sm { margin-top: $spacing-sm; }
.ml-sm { margin-left: $spacing-sm; }

.card-header { display: flex; justify-content: space-between; align-items: center; }

.discussion-list { max-height: 300px; overflow-y: auto; }
.discussion-item { padding: $spacing-sm 0; border-bottom: 1px solid $border-color;
  .disc-author { color: $primary-color; font-weight: 600; margin-right: $spacing-sm; }
  .disc-content { font-size: $font-size-sm; }
  .disc-time { font-size: $font-size-xs; color: $text-disabled; margin-left: $spacing-sm; }
}
.disc-input { padding-top: $spacing-md; border-top: 1px solid $border-color; }

.file-list { }
.file-item { display: flex; align-items: center; gap: $spacing-sm; padding: $spacing-sm 0; border-bottom: 1px solid $border-color;
  .file-name { flex: 1; font-size: $font-size-sm; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
}
</style>
