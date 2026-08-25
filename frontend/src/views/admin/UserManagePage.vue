<template>
  <div class="page-container">
    <h2>用户管理</h2>
    <el-card>
      <el-table :data="users" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="phone" label="手机号" width="140" />
        <el-table-column prop="role" label="角色" width="80">
          <template #default="{row}"><el-tag size="small">{{ row.role }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80">
          <template #default="{row}"><el-tag :type="row.is_active?'success':'danger'" size="small">{{ row.is_active?'正常':'禁用' }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" width="160">
          <template #default="{row}">{{ row.created_at?.slice(0,16).replace('T',' ') }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{row}">
            <el-button link :type="row.is_active?'danger':''" size="small" @click="toggleActive(row)">
              {{ row.is_active ? '禁用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import client from '@/api/client'

const loading = ref(false)
const users = ref<any[]>([])

async function fetchData() {
  loading.value = true
  try {
    const res = await client.get('/admin/users', { params: { page_size: 100 } })
    users.value = res.data.items || []
  } finally { loading.value = false }
}

async function toggleActive(row: any) {
  await client.put(`/admin/users/${row.id}/toggle-active`, { is_active: !row.is_active })
  ElMessage.success('已更新')
  await fetchData()
}

onMounted(fetchData)
</script>
