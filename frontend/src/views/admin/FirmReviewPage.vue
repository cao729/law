<template>
  <div class="page-container">
    <h2>律所认证审核</h2>

    <el-row :gutter="16" class="mb-lg">
      <el-col :span="6">
        <el-select v-model="statusFilter" placeholder="审核状态" clearable @change="fetchData" style="width:100%">
          <el-option label="全部" value="" />
          <el-option label="待审核" value="REVIEWING" />
          <el-option label="已通过" value="APPROVED" />
          <el-option label="已驳回" value="REJECTED" />
          <el-option label="待提交" value="PENDING" />
        </el-select>
      </el-col>
    </el-row>

    <el-card>
      <el-table :data="firms" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="律所名称" min-width="180" />
        <el-table-column prop="credit_code" label="统一社会信用代码" width="180" />
        <el-table-column prop="address" label="地址" min-width="200" show-overflow-tooltip />
        <el-table-column prop="contact_phone" label="联系电话" width="120" />
        <el-table-column prop="member_count" label="成员数" width="80" />
        <el-table-column prop="verify_status" label="审核状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.verify_status === 'APPROVED' ? 'success' : row.verify_status === 'REJECTED' ? 'danger' : 'warning'" size="small">
              {{ statusLabel(row.verify_status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <template v-if="row.verify_status === 'REVIEWING' || row.verify_status === 'PENDING'">
              <el-button link type="success" size="small" @click="verify(row.id, true)">通过</el-button>
              <el-button link type="danger" size="small" @click="verify(row.id, false)">驳回</el-button>
            </template>
            <template v-else-if="row.verify_status === 'REJECTED'">
              <el-button link type="success" size="small" @click="verify(row.id, true)">重新通过</el-button>
              <el-tooltip :content="row.reject_reason" placement="top">
                <el-button link type="info" size="small">查看原因</el-button>
              </el-tooltip>
            </template>
            <el-tag v-else size="small" type="success">已完成</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import client from '@/api/client'

const loading = ref(false)
const firms = ref<any[]>([])
const statusFilter = ref('')

function statusLabel(s: string) {
  const map: Record<string, string> = { PENDING: '待提交', REVIEWING: '待审核', APPROVED: '已通过', REJECTED: '已驳回' }
  return map[s] || s
}

function formatDate(iso: string) {
  return iso?.slice(0, 16).replace('T', ' ') || ''
}

async function fetchData() {
  loading.value = true
  try {
    const params: any = { page_size: 100 }
    if (statusFilter.value) params.status = statusFilter.value
    const res = await client.get('/admin/firms', { params })
    firms.value = res.data?.items || []
  } finally { loading.value = false }
}

async function verify(id: number, approve: boolean) {
  let reason = ''
  if (!approve) {
    try {
      reason = (await ElMessageBox.prompt('请输入驳回原因', '驳回')).value
    } catch { return }
  }
  await client.put(`/admin/firms/${id}/verify`, { approve, reject_reason: reason })
  ElMessage.success(approve ? '已通过' : '已驳回')
  await fetchData()
}

onMounted(fetchData)
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
</style>
