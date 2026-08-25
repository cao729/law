<template>
  <div class="knowledge-page">
    <h2>法律知识库</h2>
    <el-tabs v-model="tab">
      <el-tab-pane label="法规检索" name="regulations" />
      <el-tab-pane label="案例检索" name="cases" />
      <el-tab-pane label="AI 语义匹配" name="semantic" />
    </el-tabs>

    <!-- Search Bar -->
    <el-card class="mb-lg" v-if="tab !== 'semantic'">
      <el-input v-model="keyword" placeholder="输入关键词搜索..." clearable @keyup.enter="search" size="large" class="mb-md">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <el-select v-if="tab==='cases'" v-model="causeFilter" placeholder="案由" clearable @change="search">
          <el-option v-for="c in causes" :key="c" :label="c" :value="c" />
        </el-select>
        <el-select v-if="tab==='regulations'" v-model="catFilter" placeholder="分类" clearable @change="search">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
        <template v-if="tab==='cases'">
          <el-select v-model="levelFilter" placeholder="法院层级" clearable @change="search">
            <el-option label="最高法院" value="SUPREME" />
            <el-option label="高级法院" value="HIGH" />
            <el-option label="中级法院" value="MIDDLE" />
            <el-option label="基层法院" value="BASIC" />
          </el-select>
          <el-input v-model="yearFilter" placeholder="年份" clearable @change="search" style="width:80px" />
          <el-input v-model="provinceFilter" placeholder="省份" clearable @change="search" style="width:100px" />
        </template>
        <el-button type="primary" @click="search">搜索</el-button>
      </div>
    </el-card>

    <!-- AI Semantic Search -->
    <el-card class="mb-lg" v-if="tab === 'semantic'">
      <el-input v-model="semanticText" type="textarea" :rows="5" placeholder="输入一段案情描述（50~2000字），AI将为您匹配最相似的指导案例、公报案例及本地判决..." maxlength="2000" show-word-limit />
      <el-button type="primary" size="large" class="mt-md" :loading="semanticLoading" @click="semanticSearch" :disabled="semanticText.length < 50">
        开始语义匹配
      </el-button>
    </el-card>

    <!-- Results -->
    <el-card>
      <div v-if="loading" v-loading="loading" style="min-height:200px" />

      <div v-else-if="items.length === 0 && !keyword && !semanticText">
        <el-empty description="输入关键词或选择AI语义匹配开始检索" />
      </div>
      <div v-else-if="items.length === 0">
        <el-empty description="未找到匹配结果" />
      </div>

      <div v-for="item in items" :key="item.id" class="result-item" @click="openDetail(item)">
        <h4 class="result-title" v-html="highlight(item.title || item.case_name || '')" />
        <div class="result-meta" v-if="tab !== 'regulations'">
          <el-tag size="small">{{ item.court || item.cause_of_action || '' }}</el-tag>
          <span v-if="item.case_number">{{ item.case_number }}</span>
          <span v-if="item.judgment_date">裁判日期: {{ item.judgment_date }}</span>
        </div>
        <div class="result-meta" v-else>
          <el-tag size="small">{{ item.category || '' }}</el-tag>
          <span v-if="item.issuing_authority">{{ item.issuing_authority }}</span>
          <span v-if="item.publish_date">发布: {{ item.publish_date }}</span>
        </div>
        <p class="result-snippet" v-html="highlight(item.snippet || (item.content || '').slice(0,200))" />
      </div>

      <el-pagination v-if="total > pageSize" class="mt-lg" v-model:current-page="page" :page-size="pageSize" :total="total" layout="prev, pager, next" @current-change="search" />
    </el-card>

    <!-- Detail Dialog -->
    <el-dialog v-model="showDetail" :title="detailItem?.title || detailItem?.case_name || '详情'" width="750px">
      <div class="detail-content" v-if="detailItem">
        <el-descriptions :column="2" border size="small" class="mb-md">
          <template v-if="tab==='regulations' || tab==='semantic'">
            <el-descriptions-item label="发布机关">{{ detailItem.issuing_authority || '-' }}</el-descriptions-item>
            <el-descriptions-item label="文号">{{ detailItem.document_number || '-' }}</el-descriptions-item>
            <el-descriptions-item label="发布/生效">{{ detailItem.publish_date || '-' }} / {{ detailItem.effective_date || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态">{{ detailItem.status || '-' }}</el-descriptions-item>
          </template>
          <template v-else>
            <el-descriptions-item label="审理法院">{{ detailItem.court || '-' }}</el-descriptions-item>
            <el-descriptions-item label="案号">{{ detailItem.case_number || '-' }}</el-descriptions-item>
            <el-descriptions-item label="案由">{{ detailItem.cause_of_action || '-' }}</el-descriptions-item>
            <el-descriptions-item label="裁判日期">{{ detailItem.judgment_date || '-' }}</el-descriptions-item>
          </template>
        </el-descriptions>
        <div class="detail-text" v-html="(detailItem.content || '').replace(/\n/g,'<br/>')" />
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import client from '@/api/client'

const tab = ref('regulations')
const keyword = ref('')
const causeFilter = ref('')
const catFilter = ref('')
const levelFilter = ref('')
const yearFilter = ref('')
const provinceFilter = ref('')
const semanticText = ref('')
const loading = ref(false)
const semanticLoading = ref(false)
const items = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)
const categories = ref<string[]>([])
const causes = ref<string[]>([])
const showDetail = ref(false)
const detailItem = ref<any>(null)

function highlight(text: string): string {
  if (!text || !keyword.value) return text || ''
  const re = new RegExp(`(${keyword.value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')})`, 'gi')
  return text.replace(re, '<mark style="background:#fff3cd;padding:1px 2px">$1</mark>')
}

async function search() {
  loading.value = true
  try {
    const endpoint = tab.value === 'regulations' ? '/knowledge/regulations/' : '/knowledge/cases/'
    const params: any = { keyword: keyword.value, page: page.value, page_size: pageSize.value }
    if (tab.value === 'cases') {
      if (causeFilter.value) params.cause_of_action = causeFilter.value
      if (levelFilter.value) params.court_level = levelFilter.value
      if (yearFilter.value) params.year = Number(yearFilter.value)
      if (provinceFilter.value) params.province = provinceFilter.value
    } else {
      if (catFilter.value) params.category = catFilter.value
    }
    const res = await client.get(endpoint, { params })
    items.value = (res.data?.items || []).map((i: any) => ({ ...i, snippet: (i.content || '').slice(0, 200) }))
    total.value = res.data?.total || 0
  } finally { loading.value = false }
}

async function semanticSearch() {
  if (semanticText.value.length < 50) { ElMessage.warning('请至少输入50字描述'); return }
  semanticLoading.value = true
  try {
    const res = await client.post('/knowledge/semantic-search/', { text: semanticText.value })
    items.value = (res.data?.results || []).map((r: any) => ({ ...r, snippet: r.snippet || (r.content || '').slice(0, 200) }))
    total.value = res.data?.count || 0
  } finally { semanticLoading.value = false }
}

async function openDetail(item: any) {
  try {
    const endpoint = tab.value === 'regulations'
      ? `/knowledge/regulations/${item.id}`
      : `/knowledge/cases/${item.id}`
    const res = await client.get(endpoint)
    detailItem.value = res.data
    showDetail.value = true
  } catch { ElMessage.error('获取详情失败') }
}

async function loadFilters() {
  try { const r = await client.get('/knowledge/regulations/categories'); categories.value = r.data || [] } catch { /* */ }
  try { const r = await client.get('/knowledge/cases/causes'); causes.value = r.data || [] } catch { /* */ }
}

watch(tab, () => { page.value = 1; items.value = []; total.value = 0 })

async function autoCheckLawUpdates() {
  try { await client.get('/knowledge/law-updates/check') } catch { /* silent */ }
}

onMounted(() => { loadFilters(); autoCheckLawUpdates() })
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
.mt-md { margin-top: $spacing-md; }
.mt-lg { margin-top: $spacing-lg; }
.mb-md { margin-bottom: $spacing-md; }
.result-item { padding: $spacing-md; border-bottom: 1px solid $border-color; cursor: pointer; &:hover { background: #f0f7ff; } }
.result-title { margin: 0 0 4px; font-size: 16px; }
.result-meta { display: flex; gap: $spacing-sm; color: $text-secondary; font-size: 13px; margin-bottom: 4px; }
.result-snippet { color: $text-secondary; font-size: 14px; margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.detail-content { max-height: 60vh; overflow-y: auto; }
.detail-text { line-height: 1.9; font-size: 14px; }
</style>
