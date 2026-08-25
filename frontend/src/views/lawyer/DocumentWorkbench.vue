<template>
  <div class="document-workbench">
    <h2>AI 文书工作台</h2>

    <el-row :gutter="20" style="height: calc(100vh - 160px)">
      <!-- Template Navigator -->
      <el-col :span="6">
        <el-card class="template-panel">
          <template #header><strong>文书模板</strong></template>
          <el-input v-model="templateSearch" placeholder="搜索模板..." clearable size="small" class="mb-md" />
          <el-tree
            :data="templateTree"
            :props="{ children: 'children', label: 'label' }"
            node-key="key"
            highlight-current
            @node-click="onTemplateClick"
            :filter-node-method="filterNode"
            ref="treeRef"
          />
        </el-card>
      </el-col>

      <!-- Document List & Editor -->
      <el-col :span="18">
        <el-card class="doc-list-panel">
          <template #header>
            <div class="panel-header">
              <strong>我的文书</strong>
                <el-select v-model="statusFilter" placeholder="状态" size="small" style="width:120px" clearable>
                  <el-option label="草稿" value="DRAFT" />
                  <el-option label="定稿" value="FINAL" />
                </el-select>
                <el-button
                  v-if="selectedTemplate"
                  type="primary"
                  size="small"
                  class="ml-sm"
                  @click="createFromTemplate"
                >
                  新建 {{ selectedTemplate.name }}
                </el-button>
            </div>
          </template>

          <el-table :data="documents" stripe v-loading="loading" height="calc(100vh - 300px)" @selection-change="onSelectionChange" ref="docTable">
            <el-table-column type="selection" width="40" />
            <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip @click="openEditor" />
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="row.status === 'FINAL' ? 'success' : 'info'" size="small">
                  {{ row.status === 'FINAL' ? '定稿' : '草稿' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="updated_at" label="更新时间" width="180">
              <template #default="{ row }">
                {{ row.updated_at?.slice(0, 16).replace('T', ' ') }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="160" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click.stop="openEditor(row)">编辑</el-button>
                <el-button link type="success" size="small" @click.stop="quickGenerate(row)">生成</el-button>
                <el-button link type="danger" size="small" @click.stop="deleteDoc(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="selectedDocs.length > 0" class="batch-bar">
            <span>已选 {{ selectedDocs.length }} 项</span>
            <el-button size="small" @click="batchDownload">批量下载 Word</el-button>
            <el-button size="small" type="danger" @click="batchDelete">批量删除</el-button>
          </div>

          <el-empty v-if="!loading && !documents.length" description="暂未创建文书" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Quick Generation Dialog -->
    <el-dialog v-model="showGenDialog" :title="`生成文书：${genDocTitle}`" width="560px">
      <el-form :model="genParams" label-width="100px">
        <el-form-item label="案件信息" required>
          <el-input v-model="caseInfo" type="textarea" :rows="5" placeholder="请详细描述案件基本情况、当事人信息、事实经过等..." />
        </el-form-item>
        <el-divider content-position="left">模板参数</el-divider>
        <el-form-item v-for="(param, key) in currentTemplateParams" :key="key" :label="key">
          <el-input v-model="genParams[key]" :placeholder="`请输入${key}`" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGenDialog = false">取消</el-button>
        <el-button type="primary" :loading="generating" @click="doGenerate" :disabled="!caseInfo.trim()">开始生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { ElTree } from 'element-plus'
import { documentsAPI } from '@/api/modules/documents'
import client from '@/api/client'

const router = useRouter()
const treeRef = ref<InstanceType<typeof ElTree>>()
const loading = ref(false)
const templateSearch = ref('')
const statusFilter = ref('')
const selectedTemplate = ref<any>(null)
const currentTemplateParams = ref<Record<string, any>>({})

const documents = ref<any[]>([])
const templateTree = ref<any[]>([])
const showGenDialog = ref(false)
const genDocTitle = ref('')
const genDocId = ref(0)
const genParams = reactive<Record<string, any>>({})
const caseInfo = ref('')
const generating = ref(false)
const selectedDocs = ref<any[]>([])
const docTable = ref()

function onSelectionChange(rows: any[]) { selectedDocs.value = rows }

async function batchDownload() {
  for (const doc of selectedDocs.value) {
    try {
      const token = localStorage.getItem('access_token')
      const res = await fetch(`/api/v1/documents/${doc.id}/download`, { headers: token ? { Authorization:'Bearer '+token } : {} })
      if (res.ok) {
        const blob = await res.blob()
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (doc.title||'document')+'.docx'; a.click()
      }
    } catch { /* continue */ }
  }
  ElMessage.success(`已导出 ${selectedDocs.value.length} 个文件`)
}

async function batchDelete() {
  try {
    await ElMessageBox.confirm(`确定删除 ${selectedDocs.value.length} 篇文书？`, '批量删除', { type: 'warning' })
    for (const doc of selectedDocs.value) {
      await client.delete(`/documents/${doc.id}`)
    }
    ElMessage.success('已删除')
    await fetchDocuments()
  } catch { /* cancelled */ }
}

function buildTree(templatesByCategory: Record<string, any>) {
  const tree: any[] = []
  for (const [cat, subCats] of Object.entries(templatesByCategory)) {
    const children: any[] = []
    for (const [sub, templates] of Object.entries(subCats)) {
      children.push({
        key: `${cat}/${sub}`,
        label: sub,
        children: (templates as any[]).map((t: any) => ({
          key: `${cat}/${sub}/${t.id}`,
          label: t.name,
          template: t,
        })),
      })
    }
    tree.push({ key: cat, label: cat, children })
  }
  return tree
}

function filterNode(value: string, data: any) {
  if (!value) return true
  return data.label.includes(value)
}

async function fetchTemplates() {
  const res = await documentsAPI.listTemplates()
  templateTree.value = buildTree(res.data.templates)
}

async function fetchDocuments() {
  loading.value = true
  try {
    const params: any = { page_size: 100 }
    if (statusFilter.value) params.status = statusFilter.value
    const res = await documentsAPI.list(params)
    documents.value = res.data.items
  } finally {
    loading.value = false
  }
}

function onTemplateClick(data: any) {
  if (data.template) {
    selectedTemplate.value = data.template
    currentTemplateParams.value = data.template.required_params || {}
  }
}

async function createFromTemplate() {
  if (!selectedTemplate.value) return
  // Prompt for title
  let title = ''
  try {
    const { value } = await ElMessageBox.prompt('请输入文书标题', '新建文书', {
      confirmButtonText: '创建',
      inputValue: selectedTemplate.value.name,
    })
    title = value
  } catch { return }
  try {
    const res = await documentsAPI.create({ template_id: selectedTemplate.value.id, title })
    ElMessage.success('文书已创建')
    await fetchDocuments()
    openEditor({ id: res.data.id })
  } catch { /* handled */ }
}

function openEditor(doc: any) {
  router.push(`/lawyer/documents/${doc.id}`)
}

function quickGenerate(doc: any) {
  genDocId.value = doc.id
  genDocTitle.value = doc.title
  Object.keys(genParams).forEach(k => delete genParams[k])
  caseInfo.value = ''
  showGenDialog.value = true
}

async function doGenerate() {
  generating.value = true
  try {
    await documentsAPI.generate(genDocId.value, { case_info: caseInfo.value, ...genParams })
    ElMessage.success('文书生成成功，正在打开编辑器')
    showGenDialog.value = false
    router.push(`/lawyer/documents/${genDocId.value}`)
  } catch {
    ElMessage.error('生成失败')
  } finally {
    generating.value = false
  }
}

async function deleteDoc(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除文书「${row.title}」？`, '确认删除', { type: 'warning' })
    await client.delete(`/documents/${row.id}`)
    ElMessage.success('已删除')
    await fetchDocuments()
  } catch { /* cancelled or error */ }
}

onMounted(() => {
  fetchTemplates()
  fetchDocuments()
})
</script>

<style lang="scss" scoped>
.template-panel {
  height: 100%;
  :deep(.el-card__body) { overflow-y: auto; }
}

.doc-list-panel {
  height: 100%;
  :deep(.el-card__body) { padding: 0; }
}

.panel-header {
  display: flex; justify-content: space-between; align-items: center;
}

.batch-bar { display:flex; align-items:center; gap:12px; padding:8px 16px; background:#e8f4ff; border-radius:4px; margin-top:8px; }
.sub-none { color: $text-secondary; font-size: 13px; }
.mb-md { margin-bottom: $spacing-md; }
.ml-sm { margin-left: $spacing-sm; }
</style>
