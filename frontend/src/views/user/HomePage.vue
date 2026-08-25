<template>
  <div class="assistant-page">
    <section class="assistant-workspace">
      <aside class="case-panel">
        <div class="panel-heading">
          <span class="panel-kicker">今日工作台</span>
          <strong>法律咨询</strong>
        </div>

        <div class="case-status">
          <span class="status-dot" />
          <div>
            <strong>Dify 云端已接入</strong>
            <small>AI 法律助手 · 案例库检索</small>
          </div>
        </div>

        <div class="prompt-group">
          <button
            v-for="item in suggestQuestions"
            :key="item.title"
            class="prompt-card"
            type="button"
            @click="sendMessage(item.question)"
          >
            <span>{{ item.title }}</span>
            <small>{{ item.desc }}</small>
          </button>
        </div>

        <div class="mini-actions">
          <button type="button" @click="$router.push('/user/knowledge')">
            <el-icon><Collection /></el-icon>
            知识库
          </button>
          <button type="button" @click="$router.push('/user/lawyers')">
            <el-icon><Search /></el-icon>
            找律师
          </button>
        </div>
      </aside>

      <main class="chat-panel">
        <header class="chat-hero">
          <div>
            <p class="eyebrow">LawCloud AI</p>
            <h1>把复杂法律问题整理成清晰方案</h1>
            <p>围绕事实、证据、风险和下一步动作生成结构化答复。</p>
          </div>
          <div class="hero-stats" aria-label="服务状态">
            <span>
              <strong>24h</strong>
              <small>在线响应</small>
            </span>
            <span>
              <strong>云端</strong>
              <small>Dify 工作流</small>
            </span>
          </div>
        </header>

        <div ref="msgContainer" class="message-list">
          <div
            v-for="(msg, idx) in messages"
            :key="idx"
            class="message-row"
            :class="msg.role"
          >
            <div class="avatar">
              <el-icon v-if="msg.role === 'assistant'"><Service /></el-icon>
              <el-icon v-else><UserFilled /></el-icon>
            </div>
            <div class="message-body">
              <div class="bubble" v-html="msg.content" />
              <div v-if="msg.lawyers?.length" class="lawyer-list">
                <button
                  v-for="lawyer in msg.lawyers"
                  :key="lawyer.id"
                  class="lawyer-card"
                  type="button"
                  @click="$router.push(`/user/lawyers/${lawyer.id}`)"
                >
                  <el-avatar :size="36" icon="UserFilled" />
                  <span>
                    <strong>{{ lawyer.real_name || '认证律师' }}</strong>
                    <small>{{ formatSpecialties(lawyer.specialties) }}</small>
                  </span>
                </button>
              </div>
            </div>
          </div>

          <div v-if="loading" class="message-row assistant">
            <div class="avatar"><el-icon><Service /></el-icon></div>
            <div class="bubble typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        </div>

        <footer class="composer">
          <div class="composer-tools">
            <button
              v-for="item in quickActions"
              :key="item"
              type="button"
              @click="inputText = item"
            >
              {{ item }}
            </button>
          </div>

          <div class="input-shell">
            <el-input
              v-model="inputText"
              class="composer-input"
              type="textarea"
              :maxlength="2000"
              :rows="3"
              resize="none"
              placeholder="例如：公司拖欠工资两个月，我有哪些维权路径？"
              @keyup.enter.exact.prevent="sendMessage()"
            />
            <div class="composer-actions">
              <span>{{ inputText.length }}/2000</span>
              <div class="action-buttons">
                <el-button v-if="hasRealConversation" plain @click="clearChat">
                  <el-icon><Delete /></el-icon>
                  清空
                </el-button>
                <el-button
                  type="primary"
                  :disabled="!inputText.trim() || loading"
                  :loading="loading"
                  @click="sendMessage()"
                >
                  <el-icon><Promotion /></el-icon>
                  发送
                </el-button>
              </div>
            </div>
          </div>
        </footer>
      </main>

      <aside class="insight-panel">
        <div class="panel-heading compact">
          <span class="panel-kicker">案件要点</span>
          <strong>答复结构</strong>
        </div>

        <div class="timeline">
          <span v-for="step in answerSteps" :key="step">
            <i />
            {{ step }}
          </span>
        </div>

        <div class="notice-box">
          <el-icon><InfoFilled /></el-icon>
          <span>AI 答复仅供参考，正式决策建议咨询执业律师。</span>
        </div>
      </aside>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import {
  Collection,
  Delete,
  InfoFilled,
  Promotion,
  Search,
  Service,
  UserFilled,
} from '@element-plus/icons-vue'
import client from '@/api/client'
import { useAuthStore } from '@/stores/auth'

interface Message {
  role: 'user' | 'assistant'
  content: string
  lawyers?: any[]
  system?: boolean
}

const authStore = useAuthStore()
const inputText = ref('')
const loading = ref(false)
const msgContainer = ref<HTMLDivElement>()
const messages = ref<Message[]>([])
let restoringMessages = false

const suggestQuestions = [
  {
    title: '劳动争议',
    desc: '合同、工资、补偿',
    question: '劳动合同到期公司不续签，我可以主张哪些补偿？',
  },
  {
    title: '婚姻家事',
    desc: '财产、抚养、债务',
    question: '离婚时房产和存款通常如何分割？',
  },
  {
    title: '民间借贷',
    desc: '欠款、利息、时效',
    question: '民间借贷超过诉讼时效后还能怎么处理？',
  },
  {
    title: '交通事故',
    desc: '责任、赔偿、证据',
    question: '交通事故赔偿项目一般如何计算？',
  },
]

const quickActions = ['整理时间线', '列证据清单', '评估诉讼风险']
const answerSteps = ['事实识别', '法律关系', '法规案例', '风险提示', '行动建议']

const hasRealConversation = computed(() => messages.value.some((msg) => !msg.system))

function getChatStorageKey(): string {
  const userKey = authStore.user?.id || authStore.user?.phone || 'anonymous'
  return `lawcloud:ai-assistant:${userKey}`
}

function isValidMessage(value: any): value is Message {
  return value && ['user', 'assistant'].includes(value.role) && typeof value.content === 'string'
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function formatMarkdown(text: string): string {
  let html = escapeHtml(text || '')
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  html = html.replace(/^###\s(.+)$/gm, '<h4>$1</h4>')
  html = html.replace(/^##\s(.+)$/gm, '<h3>$1</h3>')
  html = html.replace(/^(\d+)\.\s(.+)$/gm, '<p class="ordered"><b>$1.</b> $2</p>')
  html = html.replace(/\n/g, '<br/>')
  return html
}

function welcomeMessage(): Message {
  const phone = authStore.user?.phone || ''
  const displayName = phone ? `${phone.slice(0, 3)}****${phone.slice(7)}` : '您好'
  return {
    role: 'assistant',
    system: true,
    content: `
      <p><strong>${displayName}</strong>，欢迎回到律智云。</p>
      <p>当前会话会自动保存在本机，切换到咨询、文书或知识库页面后再回来也会继续保留。</p>
    `,
  }
}

function loadStoredMessages() {
  try {
    const raw = localStorage.getItem(getChatStorageKey())
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return
    messages.value = parsed.filter(isValidMessage).slice(-100)
  } catch {
    messages.value = []
  }
}

function saveMessages() {
  if (restoringMessages) return
  try {
    const persisted = messages.value.filter((msg) => !msg.system).slice(-100)
    localStorage.setItem(getChatStorageKey(), JSON.stringify(persisted))
  } catch {
    // Ignore storage quota or private mode failures.
  }
}

function ensureWelcome() {
  if (messages.value.length === 0) {
    messages.value = [welcomeMessage()]
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (msgContainer.value) {
      msgContainer.value.scrollTop = msgContainer.value.scrollHeight
    }
  })
}

function clearChat() {
  messages.value = [welcomeMessage()]
  try {
    localStorage.removeItem(getChatStorageKey())
  } catch {
    // noop
  }
  scrollToBottom()
}

function formatSpecialties(specialties?: string[]) {
  return specialties?.length ? specialties.slice(0, 2).join('、') : '法律服务'
}

async function sendMessage(text?: string) {
  const question = (text || inputText.value).trim()
  if (!question || question.length < 2 || question.length > 2000 || loading.value) return

  messages.value.push({ role: 'user', content: escapeHtml(question) })
  inputText.value = ''
  loading.value = true
  scrollToBottom()

  try {
    const res = await client.post('/knowledge/ai-chat', {
      question,
      user: authStore.user?.phone || 'anonymous',
    })
    const data = res?.data || {}
    let content = `<div class="ai-reply">${formatMarkdown(data.reply || '抱歉，服务暂时不可用。')}</div>`

    if (data.regulations?.length) {
      content += `<div class="reference"><strong>相关法规</strong>${data.regulations
        .map((r: any) => `<p>${escapeHtml(r.title || '')}</p>`)
        .join('')}</div>`
    }

    if (data.cases?.length) {
      content += `<div class="reference"><strong>参考案例</strong>${data.cases
        .map((c: any) => `<p><b>${escapeHtml(c.title || '')}</b>${c.court ? ` · ${escapeHtml(c.court)}` : ''}</p>`)
        .join('')}</div>`
    }

    content += '<p class="disclaimer">以上分析不构成正式法律意见，复杂事项建议进一步咨询专业律师。</p>'
    messages.value.push({ role: 'assistant', content, lawyers: data.lawyers || [] })
  } catch {
    messages.value.push({
      role: 'assistant',
      content: '<p>抱歉，AI 法律助手暂时无法连接。请稍后再试。</p>',
    })
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

watch(messages, saveMessages, { deep: true })

onMounted(() => {
  restoringMessages = true
  loadStoredMessages()
  ensureWelcome()
  restoringMessages = false
  scrollToBottom()
})
</script>

<style lang="scss" scoped>
.assistant-page {
  min-height: calc(100vh - 68px);
  padding: 24px 0 0;
}

.assistant-workspace {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr) 232px;
  gap: 16px;
  max-width: 1320px;
  min-height: calc(100vh - 116px);
  margin: 0 auto;
}

.case-panel,
.chat-panel,
.insight-panel {
  border: 1px solid rgba(218, 224, 232, 0.92);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 18px 40px rgba(18, 25, 38, 0.08);
}

.case-panel,
.insight-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-self: start;
  padding: 18px;
}

.panel-heading {
  display: grid;
  gap: 4px;

  &.compact {
    margin-bottom: 2px;
  }

  strong {
    color: #1d2433;
    font-size: 22px;
  }
}

.panel-kicker {
  color: #8a6d2e;
  font-size: 12px;
  font-weight: 800;
}

.case-status {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px;
  border: 1px solid rgba(45, 140, 130, 0.18);
  border-radius: 8px;
  background: rgba(45, 140, 130, 0.08);

  strong,
  small {
    display: block;
  }

  strong {
    color: #163f3a;
    font-size: 14px;
  }

  small {
    margin-top: 2px;
    color: #60756f;
    font-size: 12px;
  }
}

.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: #2d8c82;
  box-shadow: 0 0 0 5px rgba(45, 140, 130, 0.12);
}

.prompt-group {
  display: grid;
  gap: 9px;
}

.prompt-card {
  display: grid;
  gap: 4px;
  width: 100%;
  min-height: 66px;
  padding: 12px;
  border: 1px solid rgba(218, 224, 232, 0.92);
  border-radius: 8px;
  color: #2a3344;
  background: linear-gradient(180deg, #fff, #f8fafc);
  cursor: pointer;
  text-align: left;
  transition: all 0.18s ease;

  span {
    font-weight: 800;
  }

  small {
    color: #748093;
  }

  &:hover {
    border-color: rgba(184, 150, 62, 0.42);
    transform: translateY(-1px);
    box-shadow: 0 10px 20px rgba(18, 25, 38, 0.07);
  }
}

.mini-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: auto;

  button {
    display: inline-flex;
    height: 38px;
    align-items: center;
    justify-content: center;
    gap: 6px;
    border: 1px solid rgba(218, 224, 232, 0.92);
    border-radius: 8px;
    color: #536174;
    background: #fff;
    cursor: pointer;
    font-weight: 700;
  }
}

.chat-panel {
  display: flex;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

.chat-hero {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  padding: 24px 28px;
  border-bottom: 1px solid rgba(218, 224, 232, 0.92);
  background:
    linear-gradient(135deg, rgba(31, 42, 68, 0.96), rgba(42, 64, 92, 0.94)),
    linear-gradient(90deg, rgba(184, 150, 62, 0.22), rgba(45, 140, 130, 0.18));
  color: #fff;

  .eyebrow {
    margin: 0 0 8px;
    color: #d9c27d;
    font-size: 12px;
    font-weight: 800;
    text-transform: uppercase;
  }

  h1 {
    max-width: 680px;
    margin: 0;
    font-size: 30px;
    line-height: 1.22;
    letter-spacing: 0;
  }

  p {
    max-width: 640px;
    margin: 10px 0 0;
    color: rgba(255, 255, 255, 0.76);
    line-height: 1.7;
  }
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(86px, 1fr));
  gap: 10px;
  align-self: end;

  span {
    display: grid;
    gap: 3px;
    min-width: 88px;
    padding: 12px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.08);
  }

  strong {
    color: #fff;
    font-size: 17px;
  }

  small {
    color: rgba(255, 255, 255, 0.66);
  }
}

.message-list {
  flex: 1;
  min-height: 360px;
  overflow-y: auto;
  padding: 26px 28px;
  background:
    linear-gradient(180deg, rgba(248, 250, 252, 0.72), rgba(241, 245, 249, 0.92));
}

.message-row {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;

  &.user {
    flex-direction: row-reverse;

    .avatar {
      color: #fff;
      background: #b8963e;
    }

    .bubble {
      border-color: transparent;
      color: #fff;
      background: linear-gradient(135deg, #b8963e, #8a6d2e);
      box-shadow: 0 12px 24px rgba(184, 150, 62, 0.22);
    }
  }
}

.avatar {
  display: inline-flex;
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: #2d8c82;
  background: rgba(45, 140, 130, 0.12);
  font-size: 18px;
}

.message-body {
  max-width: min(760px, 82%);
}

.bubble {
  padding: 14px 16px;
  border: 1px solid rgba(218, 224, 232, 0.92);
  border-radius: 8px;
  color: #202938;
  background: #fff;
  box-shadow: 0 10px 22px rgba(18, 25, 38, 0.055);
  line-height: 1.82;
  word-break: break-word;

  :deep(p) {
    margin: 0 0 7px;
  }

  :deep(h3),
  :deep(h4) {
    margin: 12px 0 6px;
    color: #172033;
  }

  :deep(.ordered) {
    padding-left: 9px;
    border-left: 3px solid rgba(184, 150, 62, 0.28);
  }

  :deep(.reference) {
    margin-top: 12px;
    padding: 12px;
    border: 1px solid rgba(218, 224, 232, 0.8);
    border-radius: 8px;
    background: #f8fafc;
  }

  :deep(.reference strong) {
    display: block;
    margin-bottom: 6px;
    color: #172033;
  }

  :deep(.disclaimer) {
    margin-top: 12px;
    color: #8994a7;
    font-size: 12px;
  }
}

.typing {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  min-width: 76px;

  span {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: #98a3b5;
    animation: typing 1.15s infinite ease-in-out;

    &:nth-child(2) { animation-delay: 0.16s; }
    &:nth-child(3) { animation-delay: 0.32s; }
  }
}

@keyframes typing {
  0%, 80%, 100% { transform: translateY(0); opacity: 0.42; }
  40% { transform: translateY(-4px); opacity: 1; }
}

.lawyer-list {
  display: grid;
  gap: 8px;
  margin-top: 10px;
}

.lawyer-card {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px;
  border: 1px solid rgba(218, 224, 232, 0.92);
  border-radius: 8px;
  background: #fff;
  cursor: pointer;
  text-align: left;

  strong,
  small {
    display: block;
  }

  small {
    margin-top: 2px;
    color: #748093;
  }
}

.composer {
  padding: 14px 18px 18px;
  border-top: 1px solid rgba(218, 224, 232, 0.92);
  background: rgba(255, 255, 255, 0.96);
}

.composer-tools {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
  overflow-x: auto;

  button {
    height: 32px;
    padding: 0 12px;
    border: 1px solid rgba(218, 224, 232, 0.92);
    border-radius: 8px;
    color: #536174;
    background: #fff;
    cursor: pointer;
    font-weight: 700;
    white-space: nowrap;
  }
}

.input-shell {
  padding: 8px;
  border: 1px solid rgba(184, 150, 62, 0.2);
  border-radius: 8px;
  background: #fff;
}

.composer-input {
  :deep(.el-textarea__inner) {
    border: none;
    box-shadow: none;
    line-height: 1.7;
  }
}

.composer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 2px 0;
  color: #8994a7;
  font-size: 12px;
}

.action-buttons {
  display: inline-flex;
  gap: 8px;
}

.timeline {
  display: grid;
  gap: 13px;

  span {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #344056;
    font-weight: 700;
  }

  i {
    width: 10px;
    height: 10px;
    border: 2px solid #b8963e;
    border-radius: 999px;
    background: #fff;
  }
}

.notice-box {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding: 12px;
  border: 1px solid rgba(184, 150, 62, 0.2);
  border-radius: 8px;
  color: #765f25;
  background: rgba(184, 150, 62, 0.1);
  font-size: 12px;
  line-height: 1.6;
}

@media (max-width: 1180px) {
  .assistant-workspace {
    grid-template-columns: 232px minmax(0, 1fr);
  }

  .insight-panel {
    display: none;
  }
}

@media (max-width: 860px) {
  .assistant-page {
    padding-top: 14px;
  }

  .assistant-workspace {
    grid-template-columns: 1fr;
    min-height: auto;
  }

  .case-panel {
    order: 2;
  }

  .chat-panel {
    min-height: calc(100vh - 154px);
  }

  .chat-hero {
    flex-direction: column;
    padding: 20px;

    h1 {
      font-size: 24px;
    }
  }

  .hero-stats {
    align-self: stretch;
  }

  .message-list {
    min-height: 320px;
    padding: 18px;
  }

  .message-body {
    max-width: 86%;
  }
}

@media (max-width: 560px) {
  .case-panel {
    display: none;
  }

  .chat-hero p,
  .hero-stats {
    display: none;
  }

  .message-body {
    max-width: calc(100% - 52px);
  }

  .composer-actions {
    align-items: stretch;
    flex-direction: column;
  }

  .action-buttons {
    justify-content: flex-end;
  }
}
</style>
