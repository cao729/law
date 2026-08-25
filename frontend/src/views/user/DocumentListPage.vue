<template>
  <div class="page-container">
    <div class="page-header"><h2>律师分享的文书</h2></div>

    <el-card>
      <el-table :data="docs" stripe v-loading="loading" @row-click="viewDoc">
        <el-table-column prop="title" label="文书标题" min-width="240" show-overflow-tooltip />
        <el-table-column label="时间" width="180">
          <template #default="{row}">{{ row.shared_at?.slice(0,16).replace('T',' ') }}</template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template #default="{row}">
            <el-button link type="primary" size="small" @click.stop="viewDoc(row)">查看</el-button>
            <el-button link type="success" size="small" @click.stop="downloadDoc(row.id)">下载 Word</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !docs.length" description="暂无律师分享的文书" />
    </el-card>

    <el-dialog v-model="showView" :title="viewTitle" width="700px">
      <div class="doc-viewer" v-html="viewContent"></div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import client from '@/api/client'

const loading = ref(false)
const docs = ref<any[]>([])
const showView = ref(false)
const viewTitle = ref('')
const viewContent = ref('')

async function fetchDocs() {
  loading.value = true
  try {
    const res = await client.get('/documents/shared')
    docs.value = res.data?.items || []
  } finally { loading.value = false }
}

async function viewDoc(row: any) {
  try {
    const res = await client.get(`/documents/${row.id}`)
    const d = res.data
    viewTitle.value = d.title
    viewContent.value = tiptapToHtml(d.content)
    showView.value = true
  } catch { ElMessage.error('无法查看') }
}

function tiptapToHtml(content: any): string {
  if (!content?.content) return '<p>无内容</p>'
  let html = ''
  for (const node of content.content) {
    const text = extractText(node)
    if (node.type === 'heading') html += `<h${node.attrs?.level||2} style="margin:12px 0 6px;font-weight:700">${text}</h${node.attrs?.level||2}>`
    else if (node.type === 'paragraph') html += text ? `<p style="margin:4px 0;line-height:1.8;text-indent:2em">${text}</p>` : '<br/>'
    else if (node.type === 'bulletList'||node.type==='orderedList') {
      html += '<ul style="padding-left:24px">'
      for (const item of (node.content||[])) html += `<li>${extractText(item)}</li>`
      html += '</ul>'
    }
  }
  return html || '<p>无内容</p>'
}

function extractText(node: any): string {
  if (!node) return ''
  if (node.type === 'text') return node.text || ''
  if (node.content) return node.content.map((c:any) => extractText(c)).join('')
  return ''
}

async function downloadDoc(id: number) {
  const token = localStorage.getItem('access_token')
  const res = await fetch(`/api/v1/documents/${id}/download`, { headers: token ? { Authorization:'Bearer '+token } : {} })
  if (!res.ok) { ElMessage.error('下载失败'); return }
  const blob = await res.blob()
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'document.docx'; a.click()
}

onMounted(fetchDocs)
</script>

<style lang="scss" scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-lg; }
.doc-viewer { max-height: 60vh; overflow-y: auto; padding: 16px; background: #fff; line-height: 1.8; }
</style>
