<template>
  <div class="page-container">
    <h2>我的收藏</h2>
    <el-card>
      <div v-if="lawyers.length === 0 && !loading">
        <el-empty description="暂无收藏律师" />
      </div>
      <div v-for="lawyer in lawyers" :key="lawyer.id" class="lawyer-card" @click="$router.push(`/user/lawyers/${lawyer.id}`)">
        <el-avatar :size="48" icon="UserFilled" />
        <div class="lawyer-info">
          <div class="lawyer-name">
            {{ lawyer.real_name || '律师' }}
            <el-tag v-if="lawyer.verify_status==='APPROVED'" size="small" type="warning" effect="plain">已认证</el-tag>
          </div>
          <div class="lawyer-specs">
            <el-tag v-for="s in (lawyer.specialties||[]).slice(0,3)" :key="s" size="small">{{ s }}</el-tag>
          </div>
        </div>
        <div class="lawyer-right">
          <span>执业{{ lawyer.practice_years }}年</span>
          <el-button link type="danger" size="small" @click.stop="removeFavorite(lawyer.id)">取消收藏</el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import client from '@/api/client'

const loading = ref(false)
const lawyers = ref<any[]>([])

async function fetchFavorites() {
  loading.value = true
  try {
    const res = await client.get('/lawyers/favorites/list')
    lawyers.value = res.data?.items || []
  } finally { loading.value = false }
}

async function removeFavorite(lawyerId: number) {
  await client.delete(`/lawyers/${lawyerId}/favorite`)
  ElMessage.success('已取消收藏')
  await fetchFavorites()
}

onMounted(fetchFavorites)
</script>

<style lang="scss" scoped>
.lawyer-card { display:flex; align-items:center; gap:16px; padding:16px; background:#fff; border-radius:8px; margin-bottom:8px; cursor:pointer; box-shadow:0 1px 4px rgba(0,0,0,.08); }
.lawyer-info { flex:1; }
.lawyer-name { font-weight:600; display:flex; align-items:center; gap:8px; margin-bottom:4px; }
.lawyer-specs { display:flex; gap:4px; flex-wrap:wrap; }
.lawyer-right { text-align:right; color:#999; font-size:13px; display:flex; flex-direction:column; gap:4px; }
</style>
