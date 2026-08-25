<template>
  <div class="page-container">
    <h2>律师认证审核</h2>
    <el-select v-model="statusFilter" placeholder="状态筛选" clearable @change="fetchData" class="mb-md" style="width:160px">
      <el-option label="全部" value="" />
      <el-option label="待审核" value="REVIEWING" />
      <el-option label="已通过" value="APPROVED" />
      <el-option label="已驳回" value="REJECTED" />
    </el-select>

    <el-card>
      <el-table :data="lawyers" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="real_name" label="姓名" width="100" />
        <el-table-column prop="cert_number" label="执业证号" width="160" />
        <el-table-column prop="firm_name" label="律所" />
        <el-table-column prop="verify_status" label="状态" width="100">
          <template #default="{row}"><el-tag :type="row.verify_status==='APPROVED'?'success':row.verify_status==='REJECTED'?'danger':'warning'" size="small">{{ row.verify_status }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="updated_at" label="提交时间" width="160">
          <template #default="{row}">{{ row.updated_at?.slice(0,16).replace('T',' ') }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{row}">
            <el-button v-if="row.verify_status==='REVIEWING'" link type="success" size="small" @click="verify(row.id, true)">通过</el-button>
            <el-button v-if="row.verify_status==='REVIEWING'" link type="danger" size="small" @click="reject(row.id)">驳回</el-button>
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
const lawyers = ref<any[]>([])
const statusFilter = ref('')

async function fetchData() {
  loading.value = true
  try {
    const params: any = { page_size: 100 }
    if (statusFilter.value) params.status = statusFilter.value
    const res = await client.get('/admin/lawyers', { params })
    lawyers.value = res.data.items || []
  } finally { loading.value = false }
}

async function verify(id: number, approve: boolean) {
  const reason = approve ? '' : await ElMessageBox.prompt('驳回原因', '驳回').then(r => r.value).catch(() => null)
  if (!approve && !reason) return
  await client.put(`/admin/lawyers/${id}/verify`, { approve, reject_reason: reason || '' })
  ElMessage.success(approve ? '已通过' : '已驳回')
  await fetchData()
}

async function reject(id: number) { await verify(id, false) }

onMounted(fetchData)
</script>

<style lang="scss" scoped>
.mb-md { margin-bottom: $spacing-md; }
</style>
