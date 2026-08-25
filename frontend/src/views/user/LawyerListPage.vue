<template>
  <div class="lawyer-list-page">
    <h2>找律师</h2>

    <!-- Search & Filter -->
    <el-card class="mb-lg">
      <el-row :gutter="16">
        <el-col :span="8">
          <el-input v-model="searchKeyword" placeholder="搜索律师姓名、擅长领域..." clearable @input="search" />
        </el-col>
        <el-col :span="4">
          <el-select v-model="specialtyFilter" placeholder="擅长领域" clearable @change="search" style="width:100%">
            <el-option v-for="s in specialties" :key="s" :label="s" :value="s" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="sortBy" placeholder="排序" @change="search" style="width:100%">
            <el-option label="综合排序" value="default" />
            <el-option label="评分最高" value="rating" />
            <el-option label="从业最久" value="years" />
          </el-select>
        </el-col>
      </el-row>
    </el-card>

    <!-- Lawyer List -->
    <div v-loading="loading">
      <div v-if="lawyers.length === 0 && !loading">
        <el-empty description="暂无匹配律师" />
      </div>

      <div v-for="lawyer in lawyers" :key="lawyer.id" class="lawyer-card" @click="openDetail(lawyer.id)">
        <el-avatar :size="64" icon="UserFilled" :src="lawyer.avatar_url" />
        <div class="lawyer-main">
          <div class="lawyer-name-row">
            <span class="lawyer-name">{{ lawyer.real_name || '律师' }}</span>
            <el-icon v-if="lawyer.verify_status === 'APPROVED'" color="#f0a500" :size="18"><Medal /></el-icon>
            <el-tag v-if="lawyer.verify_status === 'APPROVED'" size="small" type="warning" effect="plain">已认证</el-tag>
          </div>
          <div class="lawyer-meta">
            <span v-if="lawyer.firm_name">{{ lawyer.firm_name }}</span>
            <span v-if="lawyer.practice_years">执业 {{ lawyer.practice_years }} 年</span>
            <span>{{ lawyer.lawyer_type === 'FIRM_TEAM' ? '律所团队' : '个体律师' }}</span>
          </div>
          <div class="lawyer-specialties">
            <el-tag v-for="s in (lawyer.specialties || []).slice(0, 4)" :key="s" size="small" class="spec-tag">{{ s }}</el-tag>
          </div>
          <p class="lawyer-bio">{{ (lawyer.bio || '暂无简介').slice(0, 100) }}{{ lawyer.bio?.length > 100 ? '...' : '' }}</p>
        </div>
        <div class="lawyer-stats">
          <div class="stat-rating">
            <span class="stat-value">{{ lawyer.avg_rating || '-' }}</span>
            <span class="stat-label">综合评分</span>
          </div>
          <div class="stat-reviews">{{ lawyer.review_count || 0 }} 条评价</div>
          <div v-if="lawyer.third_party_data?.length" class="stat-third">
            <span v-for="tp in lawyer.third_party_data" :key="tp.platform" class="third-item">
              {{ tp.platform === 'JUDGMENT' ? '文书' : tp.platform === 'WUSONG' ? '无讼' : '法宝' }} {{ tp.cases_count }} 案
            </span>
          </div>
        </div>
        <div class="lawyer-actions">
          <el-button type="primary" size="small" @click.stop="goBooking(lawyer.id)">预约咨询</el-button>
          <el-button size="small" @click.stop="openDetail(lawyer.id)">查看主页</el-button>
        </div>
      </div>
    </div>

    <!-- Pagination -->
    <div class="pagination-wrap" v-if="total > pageSize">
      <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total"
        layout="prev, pager, next" @current-change="search" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Medal } from '@element-plus/icons-vue'
import client from '@/api/client'

const router = useRouter()
const loading = ref(false)
const searchKeyword = ref('')
const specialtyFilter = ref('')
const sortBy = ref('default')
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)
const lawyers = ref<any[]>([])

const specialties = [
  '婚姻家事', '刑事辩护', '合同纠纷', '劳动仲裁', '交通事故',
  '知识产权', '公司法务', '房产纠纷', '金融证券', '行政诉讼',
]

async function search() {
  loading.value = true
  try {
    const res = await client.get('/lawyers', {
      params: {
        keyword: searchKeyword.value || undefined,
        specialty: specialtyFilter.value || undefined,
        sort_by: sortBy.value,
        page: page.value,
        page_size: pageSize.value,
      }
    })

    if (res?.data) {
      lawyers.value = res.data.items || []
      total.value = res.data.total || 0
    }
  } catch {
    lawyers.value = []
  } finally {
    loading.value = false
  }
}

function openDetail(id: number) { router.push(`/user/lawyers/${id}`) }
function goBooking(lawyerId: number) { router.push(`/user/consultations?lawyer_id=${lawyerId}`) }

onMounted(search)
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }

.lawyer-card {
  display: flex; align-items: center; gap: $spacing-lg; padding: $spacing-lg;
  background: #fff; border-radius: $radius-md; margin-bottom: $spacing-md;
  box-shadow: $shadow-sm; cursor: pointer; transition: box-shadow 0.2s;
  &:hover { box-shadow: $shadow-md; }
}

.lawyer-main { flex: 1; }
.lawyer-name-row { display: flex; align-items: center; gap: $spacing-sm; margin-bottom: 4px; }
.lawyer-name { font-size: $font-size-lg; font-weight: 600; }
.lawyer-meta { font-size: $font-size-sm; color: $text-secondary; display: flex; gap: $spacing-sm; margin-bottom: 6px; }
.lawyer-specialties { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 6px; .spec-tag { margin: 0; } }
.lawyer-bio { font-size: $font-size-sm; color: $text-secondary; margin: 0; }

.lawyer-stats {
  text-align: center; min-width: 100px;
  .stat-value { font-size: 24px; font-weight: 700; color: $warning-color; }
  .stat-label { font-size: $font-size-xs; color: $text-disabled; }
  .stat-reviews { font-size: $font-size-xs; color: $text-secondary; }
  .stat-third { font-size: $font-size-xs; color: $text-secondary; margin-top: 4px; .third-item { display: block; } }
}

.lawyer-actions { display: flex; flex-direction: column; gap: $spacing-sm; }

.pagination-wrap { display: flex; justify-content: center; margin-top: $spacing-lg; }
</style>
