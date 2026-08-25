<template>
  <div class="lawyer-detail" v-loading="loading">
    <template v-if="lawyer">
      <!-- Header -->
      <div class="profile-header">
        <el-avatar :size="80" icon="UserFilled" />
        <div class="profile-info">
          <div class="profile-name">
            <h1>{{ lawyer.real_name || '律师' }}</h1>
            <el-icon v-if="lawyer.verify_status === 'APPROVED'" color="#f0a500" :size="28"><Medal /></el-icon>
            <el-tag v-if="lawyer.verify_status === 'APPROVED'" type="warning" effect="plain">已认证</el-tag>
          </div>
          <div class="profile-meta">
            <span v-if="lawyer.firm_name">{{ lawyer.firm_name }}</span>
            <span>执业 {{ lawyer.practice_years }} 年</span>
          </div>
          <div class="profile-tags">
            <el-tag v-for="s in (lawyer.specialties || [])" :key="s" size="small">{{ s }}</el-tag>
          </div>
          <div class="profile-tags mt-sm" v-if="lawyerTags.length">
            <el-tag v-for="t in lawyerTags" :key="t.tag_name" size="small" effect="dark" :type="t.category==='expertise'?'primary':t.category==='experience'?'warning':'success'">
              {{ t.tag_name }}
            </el-tag>
          </div>
        </div>
        <div class="profile-actions">
          <el-button :type="favorited ? 'warning' : 'default'" size="large" @click="toggleFavorite" :loading="favLoading">
            {{ favorited ? '⭐ 已收藏' : '☆ 收藏' }}
          </el-button>
          <el-button type="primary" size="large" @click="goBooking">预约咨询</el-button>
        </div>
      </div>

      <!-- Third-Party Data -->
      <el-row :gutter="16" class="mb-lg" v-if="lawyer.third_party_data?.length">
        <el-col :span="8" v-for="tp in lawyer.third_party_data" :key="tp.platform">
          <el-card shadow="hover" class="text-center">
            <div class="third-value">{{ tp.cases_count }}</div>
            <div class="third-label">{{ tp.platform === 'JUDGMENT' ? '裁判文书网收录' : tp.platform === 'WUSONG' ? '无讼案例' : '北大法宝' }}</div>
          </el-card>
        </el-col>
      </el-row>

      <!-- Bio & Cases -->
      <el-card class="mb-lg">
        <template #header><strong>个人简介</strong></template>
        <p class="bio-text">{{ lawyer.bio || '律师暂未填写个人简介' }}</p>
      </el-card>

      <el-card class="mb-lg" v-if="lawyer.representative_cases?.length">
        <template #header><strong>代表性案例</strong></template>
        <div v-for="(c, idx) in lawyer.representative_cases" :key="idx" class="rep-case">
          <strong>{{ c.name || `案例 ${idx + 1}` }}</strong>
          <p>{{ c.description || '暂无描述' }}</p>
        </div>
      </el-card>

      <!-- Reviews -->
      <el-card>
        <template #header><div class="section-header"><strong>用户评价</strong><el-tag>{{ lawyer.review_count || 0 }} 条</el-tag></div></template>
        <div v-if="reviews.length">
          <div v-for="r in reviews" :key="r.id" class="review-item">
            <div class="review-header">
              <span class="review-user">{{ r.display_name }}</span>
              <el-rate :model-value="(r.rating_professional + r.rating_speed + r.rating_attitude) / 3" disabled show-score size="small" />
              <span class="review-time">{{ r.created_at?.slice(0, 10) }}</span>
            </div>
            <p class="review-comment">{{ r.comment || '用户未留下文字评价' }}</p>
          </div>
        </div>
        <el-empty v-else description="暂无评价" />
      </el-card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Medal } from '@element-plus/icons-vue'
import { lawyersAPI } from '@/api/modules/lawyers'
import client from '@/api/client'

const route = useRoute()
const router = useRouter()
const lawyerId = Number(route.params.id)
const loading = ref(false)
const lawyer = ref<any>(null)
const reviews = ref<any[]>([])
const lawyerTags = ref<any[]>([])
const favorited = ref(false)
const favLoading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    const [lRes, rRes] = await Promise.all([
      lawyersAPI.getLawyerHomepage(lawyerId),
      client.get(`/reviews/lawyers/${lawyerId}`).catch(() => ({ data: { reviews: [] } })),
    ])
    lawyer.value = lRes?.data || null
    reviews.value = rRes?.data?.reviews || []
    // Fetch tags
    try {
      const tRes = await client.get(`/reviews/lawyers/${lawyerId}/tags`)
      lawyerTags.value = tRes.data || []
    } catch { lawyerTags.value = [] }
    checkFavorite()
  } catch {
    lawyer.value = null
    reviews.value = []
  } finally {
    loading.value = false
  }
})

function goBooking() {
  router.push(`/user/consultations?lawyer_id=${lawyerId}`)
}

async function toggleFavorite() {
  favLoading.value = true
  try {
    if (favorited.value) {
      await client.delete(`/lawyers/${lawyerId}/favorite`)
    } else {
      await client.post(`/lawyers/${lawyerId}/favorite`)
    }
    favorited.value = !favorited.value
    ElMessage.success(favorited.value ? '已收藏' : '已取消收藏')
  } catch { /* */ }
  finally { favLoading.value = false }
}

async function checkFavorite() {
  try {
    const res = await client.get('/lawyers/favorites/list')
    const items = res.data?.items || []
    favorited.value = items.some((i: any) => i.id === lawyerId)
  } catch { /* */ }
}
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
.text-center { text-align: center; }
.profile-header { display: flex; align-items: center; gap: $spacing-lg; padding: $spacing-xl; background: #fff; border-radius: $radius-lg; margin-bottom: $spacing-lg; box-shadow: $shadow-sm; }
.profile-info { flex: 1; }
.profile-name { display: flex; align-items: center; gap: $spacing-sm; h1 { margin: 0; font-size: 28px; } }
.profile-meta { color: $text-secondary; margin: 4px 0; display: flex; gap: $spacing-md; }
.mt-sm { margin-top: 6px; }
.profile-tags { display: flex; gap: 4px; flex-wrap: wrap; margin-top: 6px; }
.third-value { font-size: 28px; font-weight: 700; color: $primary-color; }
.third-label { font-size: $font-size-sm; color: $text-secondary; }
.bio-text { line-height: 1.8; color: $text-secondary; }
.section-header { display: flex; justify-content: space-between; align-items: center; }
.rep-case { padding: $spacing-sm 0; border-bottom: 1px solid $border-color; p { margin: 4px 0 0; color: $text-secondary; font-size: $font-size-sm; } }
.review-item { padding: $spacing-md 0; border-bottom: 1px solid $border-color; }
.review-header { display: flex; align-items: center; gap: $spacing-md; margin-bottom: 4px; .review-user { font-weight: 600; } .review-time { color: $text-disabled; font-size: $font-size-xs; margin-left: auto; } }
.review-comment { color: $text-secondary; font-size: $font-size-sm; }
</style>
