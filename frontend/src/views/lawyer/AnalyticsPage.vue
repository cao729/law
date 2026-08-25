<template>
  <div class="page-container">
    <h2>数据看板</h2>

    <!-- Stats Cards -->
    <el-row :gutter="16" class="mb-lg">
      <el-col :span="6" v-for="s in statsCards" :key="s.label">
        <el-card shadow="hover" class="text-center">
          <div class="stat-value">{{ s.value }}</div>
          <div class="stat-label">{{ s.label }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20">
      <!-- Case by Type -->
      <el-col :span="12">
        <el-card class="mb-lg">
          <template #header><strong>案件类型分布</strong></template>
          <div v-if="analytics.cases_by_type">
            <div v-for="(count, type) in analytics.cases_by_type" :key="type" class="bar-row">
              <span class="bar-label">{{ type }}</span>
              <el-progress :percentage="Math.round(count / maxCaseCount * 100)" :stroke-width="16" :show-text="false" />
              <span class="bar-value">{{ count }}</span>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- Reviews -->
      <el-col :span="12">
        <el-card class="mb-lg">
          <template #header><strong>评价概览</strong></template>
          <div class="review-overview">
            <div class="review-score">{{ analytics.avg_rating || '-' }}<span class="score-max">/5</span></div>
            <div class="review-count">{{ analytics.review_count }} 条评价</div>
          </div>
          <div class="mt-md">
            <span>咨询转化率：<strong>{{ analytics.conversion_rate }}%</strong></span>
            <span class="ml-lg">总咨询：<strong>{{ analytics.total_bookings }}</strong></span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Case Analysis -->
    <el-card class="mb-lg">
      <template #header><strong>案情智能分析</strong></template>
      <el-row :gutter="20">
        <el-col :span="8" v-for="c in caseCards" :key="c.label">
          <div class="analysis-card">
            <div class="analysis-value" :style="{color:c.color}">{{ c.value }}</div>
            <div class="analysis-label">{{ c.label }}</div>
          </div>
        </el-col>
      </el-row>
      <div class="mt-md" v-if="caseAnalysis.type_distribution">
        <strong>案件类型分布：</strong>
        <el-tag v-for="(count, type) in caseAnalysis.type_distribution" :key="type" size="small" class="mr-sm mt-sm">
          {{ type }} ×{{ count }}
        </el-tag>
      </div>
    </el-card>

    <!-- Audit Logs -->
    <el-card class="mt-lg">
      <template #header><strong>操作日志</strong></template>
      <el-table :data="auditLogs" stripe size="small" empty-text="暂无操作记录" max-height="300">
        <el-table-column prop="action" label="操作" width="80">
          <template #default="{row}"><el-tag :type="row.action==='DELETE'?'danger':row.action==='CREATE'?'success':'info'" size="small">{{ row.action }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="target_type" label="类型" width="80" />
        <el-table-column label="目标" min-width="120">
          <template #default="{row}">{{ row.target_name || (row.target_type + '#' + row.target_id) }}</template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{row}">{{ row.created_at?.slice(0,16).replace('T',' ') }}</template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Growth Tasks -->
    <el-card class="mt-lg">
      <template #header><strong>新手律师成长任务</strong></template>
      <div v-for="task in growthTasks" :key="task.id" class="task-item">
        <el-icon :color="task.done ? '#52c41a' : '#999'" :size="20">
          <CircleCheckFilled v-if="task.done" /><CircleCheck v-else />
        </el-icon>
        <span :class="{ 'task-done': task.done }">{{ task.name }}</span>
        <el-tag v-if="task.done" size="small" type="success" class="ml-sm">已完成</el-tag>
        <span class="task-reward">奖励：{{ task.reward }}</span>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { CircleCheckFilled, CircleCheck } from '@element-plus/icons-vue'
import client from '@/api/client'

const statsCards = ref([
  { label: '在办案件', value: 0 },
  { label: '待审核文书', value: 0 },
  { label: '待接单咨询', value: 0 },
  { label: '今日到期', value: 0 },
])
const analytics = ref<any>({})
const growthTasks = ref<any[]>([])
const caseAnalysis = ref<any>({})
const auditLogs = ref<any[]>([])

const caseCards = computed(() => [
  { label: '总案件', value: caseAnalysis.value.total_cases || 0, color: '#1a73e8' },
  { label: '已结案', value: caseAnalysis.value.closed_cases || 0, color: '#52c41a' },
  { label: '结案率', value: (caseAnalysis.value.close_rate || 0) + '%', color: '#faad14' },
  { label: '平均结案(天)', value: caseAnalysis.value.avg_duration_days || 0, color: '#999' },
])

const maxCaseCount = computed(() => {
  const counts = Object.values(analytics.value.cases_by_type || {}) as number[]
  return Math.max(...counts, 1)
})

onMounted(async () => {
  try {
    const [dRes, aRes, gRes, cRes] = await Promise.all([
      client.get('/analytics/dashboard'),
      client.get('/analytics/lawyer-stats'),
      client.get('/analytics/growth-tasks'),
      client.get('/analytics/case-analysis'),
    ])
    statsCards.value[0].value = dRes.data?.active_cases || 0
    statsCards.value[1].value = dRes.data?.draft_documents || 0
    statsCards.value[2].value = dRes.data?.pending_consultations || 0
    statsCards.value[3].value = dRes.data?.today_deadlines || 0
    analytics.value = aRes.data
    growthTasks.value = gRes.data || []
    caseAnalysis.value = cRes.data || {}
    // Fetch audit logs
    try {
      const aRes = await client.get('/compliance/audit-logs', { params: { page_size: 20 } })
      auditLogs.value = aRes.data?.items || []
    } catch { auditLogs.value = [] }
  } catch { /* stub data */ }
})
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
.analysis-card { text-align:center; padding:12px; }
.analysis-value { font-size:28px; font-weight:700; }
.analysis-label { font-size:13px; color:#999; margin-top:4px; }
.mt-md { margin-top: $spacing-md; }
.mr-sm { margin-right: 4px; }
.mt-sm { margin-top: 4px; }
.ml-sm { margin-left: $spacing-sm; }
.ml-lg { margin-left: $spacing-lg; }
.text-center { text-align: center; }
.stat-value { font-size: 32px; font-weight: 700; color: $primary-color; }
.stat-label { font-size: $font-size-sm; color: $text-secondary; margin-top: 4px; }
.bar-row { display: flex; align-items: center; gap: $spacing-sm; margin-bottom: $spacing-sm; .bar-label { width: 80px; font-size: $font-size-sm; text-align: right; } .bar-value { width: 40px; font-size: $font-size-sm; } }
.review-overview { text-align: center; .review-score { font-size: 48px; font-weight: 700; color: $warning-color; .score-max { font-size: $font-size-lg; color: $text-disabled; } } }
.task-item { display: flex; align-items: center; gap: $spacing-sm; padding: $spacing-sm 0; border-bottom: 1px solid $border-color; .task-done { text-decoration: line-through; color: $text-disabled; } .task-reward { margin-left: auto; color: $text-secondary; font-size: $font-size-xs; } }
</style>
