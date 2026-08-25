<template>
  <div class="editor-page">
    <div class="editor-toolbar">
      <el-button @click="$router.back()" :icon="'ArrowLeft'">返回</el-button>
      <el-divider direction="vertical" />
      <span class="doc-title">{{ docTitle }}</span>
      <el-divider direction="vertical" />
      <el-tag :type="docStatus === 'FINAL' ? 'success' : 'info'">
        {{ docStatus === 'FINAL' ? '已定稿' : '草稿' }}
      </el-tag>
      <div style="flex:1" />
      <el-button @click="saveContent" :loading="saving">保存</el-button>
      <el-button type="warning" @click="runComplianceCheck" :loading="checking">合规检测</el-button>
      <el-button type="success" @click="finalizeDoc" :disabled="docStatus === 'FINAL'">定稿</el-button>
      <el-button @click="downloadDoc">下载 Word</el-button>
      <el-button type="warning" @click="showShareDialog = true">分享给当事人</el-button>
    </div>

    <el-row :gutter="0" class="editor-body">
      <!-- Main Editor Area -->
      <el-col :span="annotationsVisible ? 17 : 24">
        <div class="tiptap-wrapper">
          <div class="tiptap-toolbar" v-if="editor">
            <el-button-group size="small">
              <el-button @click="editor!.chain().focus().toggleBold().run()" :type="editor!.isActive('bold') ? 'primary' : ''"><strong>B</strong></el-button>
              <el-button @click="editor!.chain().focus().toggleItalic().run()" :type="editor!.isActive('italic') ? 'primary' : ''"><em>I</em></el-button>
              <el-button @click="editor!.chain().focus().toggleUnderline().run()" :type="editor!.isActive('underline') ? 'primary' : ''"><u>U</u></el-button>
            </el-button-group>
            <el-divider direction="vertical" />
            <el-button-group size="small">
              <el-button @click="editor!.chain().focus().toggleHeading({ level: 1 }).run()" :type="editor!.isActive('heading', { level: 1 }) ? 'primary' : ''">H1</el-button>
              <el-button @click="editor!.chain().focus().toggleHeading({ level: 2 }).run()" :type="editor!.isActive('heading', { level: 2 }) ? 'primary' : ''">H2</el-button>
              <el-button @click="editor!.chain().focus().toggleHeading({ level: 3 }).run()" :type="editor!.isActive('heading', { level: 3 }) ? 'primary' : ''">H3</el-button>
            </el-button-group>
            <el-divider direction="vertical" />
            <el-button-group size="small">
              <el-button @click="editor!.chain().focus().toggleBulletList().run()" :type="editor!.isActive('bulletList') ? 'primary' : ''">列表</el-button>
              <el-button @click="editor!.chain().focus().toggleOrderedList().run()" :type="editor!.isActive('orderedList') ? 'primary' : ''">编号</el-button>
              <el-button @click="editor!.chain().focus().toggleBlockquote().run()" :type="editor!.isActive('blockquote') ? 'primary' : ''">引用</el-button>
            </el-button-group>
            <el-divider direction="vertical" />
            <el-button size="small" @click="addAnnotation" :icon="'ChatLineSquare'">批注</el-button>
            <el-button size="small" @click="toggleAnnotations" :icon="'ChatDotSquare'">
              批注面板 ({{ annotations.length }})
            </el-button>
          </div>
          <div class="tiptap-content" ref="editorContainer"></div>
        </div>
        <el-empty v-if="editorError" :description="editorError">
          <el-button type="primary" @click="$router.go(0)">刷新重试</el-button>
        </el-empty>
        <el-empty v-else-if="!editor" description="正在加载编辑器..." />
      </el-col>

      <!-- Annotation Panel -->
      <el-col :span="7" v-if="annotationsVisible">
        <div class="annotation-panel">
          <div class="annotation-header">
            <strong>批注与合规</strong>
            <el-button link size="small" @click="toggleAnnotations">✕</el-button>
          </div>

          <!-- Compliance Results -->
          <div v-if="complianceResult" class="compliance-section">
            <el-alert title="合规检测结果" type="warning" show-icon :closable="false" />
            <div class="compliance-score">合规评分：<strong>{{ complianceResult.score }}</strong>/100</div>
            <div v-for="risk in complianceResult.risks" :key="risk.clause" class="risk-item">
              <el-tag size="small" :type="risk.severity === 'high' ? 'danger' : 'warning'">{{ risk.clause }}</el-tag>
              <p>{{ risk.issue }}</p>
              <p class="suggestion">建议：{{ risk.suggestion }}</p>
            </div>
          </div>

          <!-- Annotations -->
          <div class="annotation-list">
            <div v-for="a in annotations" :key="a.id" class="annotation-item" :class="{ resolved: a.resolved }">
              <div class="annotation-meta">
                <span>用户 #{{ a.user_id }}</span>
                <el-tag v-if="a.resolved" size="small" type="success">已解决</el-tag>
              </div>
              <div class="annotation-content">{{ a.content }}</div>
              <div class="annotation-replies" v-if="a.replies?.length">
                <div v-for="r in a.replies" :key="r.id" class="reply-item">
                  <span class="reply-author">#{{ r.user_id }}</span>：{{ r.content }}
                </div>
              </div>
              <el-button
                v-if="!a.resolved"
                link
                size="small"
                type="primary"
                @click="replyAnnotation(a.id)"
              >
                回复
              </el-button>
              <el-button
                v-if="!a.resolved"
                link
                size="small"
                type="success"
                @click="resolveAnnotation(a.id)"
              >
                解决
              </el-button>
            </div>
          </div>

          <!-- New Annotation Input -->
          <div class="annotation-input">
            <el-input
              v-model="newAnnotationText"
              placeholder="输入批注内容..."
              type="textarea"
              :rows="2"
              size="small"
            />
            <el-button size="small" type="primary" class="mt-sm" :disabled="!newAnnotationText.trim()" @click="submitAnnotation">
              添加批注
            </el-button>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
    <!-- Share Dialog -->
    <el-dialog v-model="showShareDialog" title="分享文书给当事人" width="400px">
      <el-form label-width="100px">
        <el-form-item label="当事人手机号">
          <el-input v-model="sharePhone" placeholder="输入当事人的注册手机号" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showShareDialog = false">取消</el-button>
        <el-button type="primary" @click="shareToClient" :disabled="!sharePhone">发送</el-button>
      </template>
    </el-dialog>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { documentsAPI } from '@/api/modules/documents'
import client from '@/api/client'

// TipTap — lazy import in onMounted to avoid SSR issues
import { Editor } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import Underline from '@tiptap/extension-underline'
import Placeholder from '@tiptap/extension-placeholder'

const route = useRoute()
const docId = Number(route.params.id)

const docTitle = ref('未命名文书')
const docStatus = ref('DRAFT')
const annotations = ref<any[]>([])
const annotationsVisible = ref(false)
const newAnnotationText = ref('')
const complianceResult = ref<any>(null)
const saving = ref(false)
const checking = ref(false)
const showShareDialog = ref(false)
const sharePhone = ref('')

let editor: Editor | null = null
const editorContainer = ref<HTMLDivElement>()

const editorError = ref('')

onMounted(async () => {
  try {
    const res = await documentsAPI.get(docId)
    docTitle.value = res.data.title || '未命名文书'
    docStatus.value = res.data.status || 'DRAFT'
    annotations.value = res.data.annotations || []
    complianceResult.value = res.data.compliance_check_result

    await nextTick()
    if (!editorContainer.value) {
      editorError.value = '编辑器容器未找到'
      return
    }
    // Calculate available height for editor
    const topOffset = editorContainer.value.getBoundingClientRect().top
    const availableHeight = window.innerHeight - topOffset - 24
    editorContainer.value.style.height = availableHeight + 'px'
    editorContainer.value.style.overflowY = 'auto'

    try {
      editor = new Editor({
        element: editorContainer.value,
        extensions: [
          StarterKit,
          Underline,
          Placeholder.configure({ placeholder: '开始编辑法律文书...' }),
        ],
        content: res.data.content || { type: 'doc', content: [{ type: 'paragraph', content: [{ type: 'text', text: res.data.title }] }] },
        editable: true,
      })
    } catch (e: any) {
      editorError.value = '编辑器初始化失败: ' + (e.message || e)
    }
  } catch (e: any) {
    editorError.value = '加载文书失败: ' + (e?.message || e || '未知错误')
  }
})

onUnmounted(() => {
  editor?.destroy()
})

async function saveContent() {
  if (!editor) return
  saving.value = true
  try {
    await documentsAPI.updateContent(docId, editor.getJSON())
    ElMessage.success('已保存')
  } finally {
    saving.value = false
  }
}

async function finalizeDoc() {
  await saveContent()
  try {
    await documentsAPI.finalize(docId)
    docStatus.value = 'FINAL'
    ElMessage.success('文书已定稿')
  } catch { /* handled */ }
}

async function runComplianceCheck() {
  checking.value = true
  try {
    const res = await documentsAPI.runComplianceCheck(docId)
    complianceResult.value = res.data
    ElMessage.success('合规检测完成')
  } finally {
    checking.value = false
  }
}

async function downloadDoc() {
  try {
    const token = localStorage.getItem('access_token')
    const res = await fetch(`/api/v1/documents/${docId}/download`, {
      headers: token ? { Authorization: 'Bearer ' + token } : {},
    })
    if (!res.ok) { ElMessage.error('下载失败'); return }
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${docTitle.value}.docx`
    a.click()
    URL.revokeObjectURL(url)
  } catch { ElMessage.error('下载失败') }
}

async function shareToClient() {
  if (!sharePhone.value) return
  try {
    await client.post(`/documents/${docId}/share`, { phone: sharePhone.value })
    ElMessage.success('分享成功')
    showShareDialog.value = false
  } catch { /* */ }
}

function toggleAnnotations() {
  annotationsVisible.value = !annotationsVisible.value
}

async function submitAnnotation() {
  if (!newAnnotationText.value.trim()) return
  try {
    const res = await documentsAPI.addAnnotation(docId, { content: newAnnotationText.value })
    annotations.value.push({ ...res.data, replies: [] })
    newAnnotationText.value = ''
    ElMessage.success('批注已添加')
  } catch { /* handled */ }
}

async function replyAnnotation(annotationId: number) {
  const text = prompt('输入回复内容：')
  if (!text) return
  try {
    await documentsAPI.addAnnotation(docId, { content: text, parent_id: annotationId })
    // Refresh
    const res = await documentsAPI.get(docId)
    annotations.value = res.data.annotations || []
  } catch { /* handled */ }
}

async function resolveAnnotation(annotationId: number) {
  try {
    await documentsAPI.resolveAnnotation(docId, annotationId)
    const target = annotations.value.find(a => a.id === annotationId)
    if (target) target.resolved = true
    ElMessage.success('批注已解决')
  } catch { /* handled */ }
}

function addAnnotation() {
  annotationsVisible.value = true
}
</script>

<style lang="scss" scoped>
.editor-page { position: absolute; top: 56px; left: 240px; right: 0; bottom: 0; display: flex; flex-direction: column; }

.editor-toolbar {
  display: flex; align-items: center; gap: $spacing-sm; padding: $spacing-sm $spacing-md;
  background: #fff; border-bottom: 1px solid $border-color; flex-shrink: 0; height: 48px;
  .doc-title { font-weight: 600; font-size: $font-size-md; }
}

.editor-body { flex: 1; min-height: 0; }

.tiptap-wrapper { height: 100%; display: flex; flex-direction: column; }

.tiptap-content {
  flex: 1; min-height: 0; overflow-y: scroll; padding: $spacing-xl; background: #fff;
}

.tiptap-toolbar {
  display: flex; align-items: center; gap: $spacing-xs; padding: $spacing-sm;
  background: #fff; border-bottom: 1px solid $border-color; flex-wrap: wrap; flex-shrink: 0;
}

.annotation-panel {
  height: 100%; background: #fafafa; border-left: 1px solid $border-color;
  display: flex; flex-direction: column; padding: $spacing-md; overflow-y: auto;
}

.annotation-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: $spacing-md; }

.compliance-section {
  margin-bottom: $spacing-md; padding: $spacing-sm; background: #fff; border-radius: $radius-sm;
  .compliance-score { font-size: $font-size-md; margin: $spacing-sm 0; }
  .risk-item { margin-bottom: $spacing-sm; p { margin: 4px 0; } .suggestion { color: $text-secondary; } }
}

.annotation-item {
  padding: $spacing-sm; background: #fff; border-radius: $radius-sm; margin-bottom: $spacing-sm;
  &.resolved { opacity: 0.6; }
  .annotation-meta { display: flex; justify-content: space-between; margin-bottom: 4px; font-size: $font-size-xs; color: $text-secondary; }
  .annotation-content { font-size: $font-size-sm; }
  .reply-item { font-size: $font-size-xs; padding: 2px 0; color: $text-secondary; .reply-author { color: $primary-color; } }
}

.annotation-input { padding-top: $spacing-md; border-top: 1px solid $border-color; }

.mt-sm { margin-top: $spacing-sm; }
</style>
