<template>
  <div class="page-container">
    <div class="page-header">
      <h2>案件管理</h2>
      <el-button type="primary" @click="showCreate = true"><el-icon><Plus /></el-icon> 新建案件</el-button>
    </div>

    <el-row :gutter="16" class="mb-lg">
      <el-col :span="8">
        <el-input v-model="searchKeyword" placeholder="搜索案件名称/案号" clearable @input="fetchCases" />
      </el-col>
      <el-col :span="4">
        <el-select v-model="statusFilter" placeholder="状态" clearable @change="fetchCases">
          <el-option label="在办" value="ACTIVE" /><el-option label="已结" value="CLOSED" /><el-option label="归档" value="ARCHIVED" />
        </el-select>
      </el-col>
    </el-row>

    <el-card>
      <el-table :data="cases" stripe v-loading="loading" @row-click="openDetail">
        <el-table-column prop="case_name" label="案件名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="cause_of_action" label="案由" width="120" />
        <el-table-column prop="court" label="受理法院" width="140" />
        <el-table-column prop="case_number" label="案号" width="140" />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{row}">
            <el-tag :type="row.status==='ACTIVE'?'success':row.status==='CLOSED'?'info':'warning'" size="small">
              {{ row.status==='ACTIVE'?'在办':row.status==='CLOSED'?'已结':'归档' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="140">
          <template #default="{row}">{{ row.updated_at?.slice(0,10) }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !cases.length" description="暂无案件" />
    </el-card>

    <!-- Create Case Dialog -->
    <el-dialog v-model="showCreate" title="新建案件" width="560px">
      <el-form :model="createForm" label-width="100px">
        <el-form-item label="案件名称" required>
          <el-input v-model="createForm.case_name" />
        </el-form-item>
        <el-form-item label="案由"><el-input v-model="createForm.cause_of_action" /></el-form-item>
        <el-form-item label="当事人"><el-input v-model="createForm.client_name" /></el-form-item>
        <el-form-item label="对方当事人"><el-input v-model="createForm.opponent_name" /></el-form-item>
        <el-form-item label="对方律师"><el-input v-model="createForm.opponent_lawyer" /></el-form-item>
        <el-form-item label="受理法院"><el-input v-model="createForm.court" /></el-form-item>
        <el-form-item label="案号"><el-input v-model="createForm.case_number" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="createForm.notes" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate=false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import client from '@/api/client'

const router = useRouter()
const loading = ref(false)
const creating = ref(false)
const showCreate = ref(false)
const searchKeyword = ref('')
const statusFilter = ref('')
const cases = ref<any[]>([])

const createForm = reactive({
  case_name: '', cause_of_action: '', client_name: '',
  opponent_name: '', opponent_lawyer: '', court: '', case_number: '', notes: '',
})

async function fetchCases() {
  loading.value = true
  try {
    const params: any = { page_size: 100 }
    if (statusFilter.value) params.status = statusFilter.value
    if (searchKeyword.value) params.keyword = searchKeyword.value
    const res = await client.get('/cases/', { params })
    cases.value = res.data.items
  } finally { loading.value = false }
}

function openDetail(row: any) { router.push(`/lawyer/cases/${row.id}`) }

async function handleCreate() {
  creating.value = true
  try {
    await client.post('/cases/', createForm)
    ElMessage.success('案件创建成功')
    showCreate.value = false
    Object.keys(createForm).forEach(k => (createForm as any)[k] = '')
    await fetchCases()
  } finally { creating.value = false }
}

onMounted(fetchCases)
</script>

<style lang="scss" scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-lg; }
.mb-lg { margin-bottom: $spacing-lg; }
</style>
