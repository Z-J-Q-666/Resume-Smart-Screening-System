<template>
  <div class="page-head">
    <div>
      <h1>AI 查询</h1>
      <p>用自然语言问数据。Agent 自己决定查哪张表、查几次，并把查询过程摊开给你看</p>
    </div>
    <div>
      <el-button :disabled="loading" :icon="RefreshLeft" @click="reset">新对话</el-button>
    </div>
  </div>

  <div class="page-body agent-body">
    <div ref="chatRef" class="chat">
      <div v-if="messages.length === 0" class="empty">
        <div class="empty-title">试试这样问</div>
        <div class="examples">
          <button v-for="q in examples" :key="q" class="example" @click="ask(q)">{{ q }}</button>
        </div>
        <p class="empty-note">
          一次问句会触发 3–5 轮模型调用，通常 10–30 秒。追问会接着上一轮，不用重复背景。
        </p>
      </div>

      <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
        <div class="bubble">
          <template v-if="m.role === 'user'">
            <div class="text">{{ m.content }}</div>
          </template>

          <template v-else>
            <div v-if="m.loading" class="thinking">
              <span class="dot"/><span class="dot"/><span class="dot"/>
              <span>正在查询（最多 5 步）</span>
            </div>

            <template v-else>
              <div class="text answer">{{ m.answer }}</div>

              <div v-if="m.truncated" class="warn">
                已到 5 步上限，答案可能不完整。把问题拆细一点再问。
              </div>

              <div v-if="m.trace && m.trace.length" class="trace">
                <div class="trace-head" @click="toggle(i)">
                  <el-icon class="caret">
                    <CaretBottom v-if="m.open"/><CaretRight v-else/>
                  </el-icon>
                  <span>查询过程 · {{ m.steps }} 步（点击展开）</span>
                </div>

                <div v-show="m.open" class="trace-body">
                  <div v-for="s in m.trace" :key="s.step" class="step">
                    <div class="step-line">
                      <span class="step-no">{{ s.step }}</span>
                      <span class="tool-name">{{ toolLabel(s.tool) }}</span>
                      <code class="tool-code">{{ s.tool }}</code>
                      <span class="cost">{{ s.costMs }}ms</span>
                    </div>
                    <div v-if="s.arguments" class="step-block">
                      <span class="step-label">参数</span>
                      <pre>{{ pretty(s.arguments) }}</pre>
                    </div>
                    <div v-if="s.result" class="step-block">
                      <span class="step-label">结果</span>
                      <pre>{{ brief(s.result) }}</pre>
                    </div>
                  </div>
                </div>
              </div>
            </template>
          </template>
        </div>
      </div>
    </div>

    <div class="composer">
      <el-input
        v-model="draft"
        type="textarea"
        :rows="2"
        resize="none"
        :disabled="loading"
        placeholder="例如：Java 后端岗分数最高的三个人差在哪（Enter 发送，Shift+Enter 换行）"
        @keydown.enter.exact.prevent="send"
      />
      <el-button type="primary" :loading="loading" @click="send">发送</el-button>
    </div>
  </div>
</template>

<script setup>
import { nextTick, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { RefreshLeft } from '@element-plus/icons-vue'
import { agentApi } from '../api'

const examples = [
  '现在有哪些岗位，各收了多少份简历',
  'Java 后端岗分数最高的三个人差在哪',
  '有没有做过 Spring Cloud 的候选人',
  '现在的 AI 调用花了多少 token'
]

const TOOL_LABEL = {
  search_applications: '搜索投递记录',
  get_application_detail: '查看投递详情',
  get_job_stats: '统计岗位数据',
  search_skills: '按技能搜索'
}

const messages = ref([])
const draft = ref('')
const loading = ref(false)
const conversationId = ref('')
const chatRef = ref()

function toolLabel(name) {
  return TOOL_LABEL[name] || name || '工具'
}

function pretty(raw) {
  if (!raw) return ''
  try {
    return JSON.stringify(JSON.parse(raw), null, 2)
  } catch {
    return String(raw)
  }
}

function brief(raw, max = 360) {
  const s = String(raw == null ? '' : raw)
  return s.length > max ? `${s.slice(0, max)}…` : s
}

function toggle(i) {
  const m = messages.value[i]
  messages.value[i] = { ...m, open: !m.open }
}

function scrollToBottom() {
  nextTick(() => {
    if (chatRef.value) {
      chatRef.value.scrollTop = chatRef.value.scrollHeight
    }
  })
}

async function ask(text) {
  const q = (text == null ? draft.value : text).trim()
  if (!q || loading.value) {
    return
  }

  draft.value = ''
  messages.value.push({ role: 'user', content: q })
  // 默认折叠查询过程：展开后 trace 比答案还长，会把结论顶出屏幕
  messages.value.push({ role: 'bot', loading: true, open: false })
  const idx = messages.value.length - 1
  loading.value = true
  scrollToBottom()

  try {
    const data = await agentApi.query(q, conversationId.value || undefined)
    messages.value[idx] = {
      role: 'bot',
      loading: false,
      open: false,
      answer: data.answer || '（模型没有给出回答）',
      trace: data.trace || [],
      steps: data.steps || 0,
      truncated: !!data.truncated
    }
    conversationId.value = data.conversationId || ''
  } catch (e) {
    // 拦截器已经弹过提示，这里把失败写进对话流，方便对照是哪一问失败的
    messages.value[idx] = {
      role: 'bot',
      loading: false,
      open: false,
      answer: `查询失败：${e.message || '未知错误'}`,
      trace: [],
      steps: 0,
      truncated: false
    }
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

function send() {
  ask()
}

function reset() {
  if (loading.value) {
    ElMessage.warning('当前查询还没结束')
    return
  }
  messages.value = []
  conversationId.value = ''
  draft.value = ''
}
</script>

<style scoped>
.agent-body {
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  padding: 0 28px 20px;
}

.chat {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 6px 4px 18px;
}

.empty {
  max-width: 560px;
  margin: 48px auto 0;
  text-align: center;
}

.empty-title {
  font-size: 13px;
  color: var(--text-sub);
  margin-bottom: 14px;
}

.examples {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.example {
  background: var(--panel-bg);
  border: 1px dashed var(--border);
  border-radius: 9px;
  padding: 11px 14px;
  font-size: 13px;
  color: var(--text-main);
  cursor: pointer;
  text-align: left;
  transition: border-color 0.15s, color 0.15s;
}

.example:hover {
  border-color: var(--accent);
  color: var(--accent);
}

.empty-note {
  margin-top: 20px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-sub);
}

.msg {
  display: flex;
  margin-bottom: 14px;
}

.msg.user {
  justify-content: flex-end;
}

.msg.bot {
  justify-content: flex-start;
}

.bubble {
  max-width: 78%;
  border-radius: 11px;
  padding: 11px 14px;
  font-size: 13.5px;
  line-height: 1.7;
}

.msg.user .bubble {
  background: var(--accent);
  color: #fff;
  border-bottom-right-radius: 3px;
}

.msg.bot .bubble {
  background: var(--panel-bg);
  border: 1px solid var(--border);
  color: var(--text-main);
  border-bottom-left-radius: 3px;
}

.answer {
  white-space: pre-wrap;
  word-break: break-word;
}

.warn {
  margin-top: 8px;
  padding: 7px 10px;
  border-radius: 7px;
  background: #fff7e6;
  border: 1px solid #ffe0a3;
  color: #8a5a00;
  font-size: 12px;
}

.thinking {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--text-sub);
  font-size: 12.5px;
}

.dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--accent);
  animation: blink 1.2s infinite;
}

.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; margin-right: 4px; }

@keyframes blink {
  0%, 80%, 100% { opacity: 0.25; }
  40% { opacity: 1; }
}

.trace {
  margin-top: 11px;
  border-top: 1px dashed var(--border);
  padding-top: 9px;
}

.trace-head {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--text-sub);
  cursor: pointer;
  user-select: none;
}

.trace-head:hover {
  color: var(--accent);
}

.caret {
  font-size: 12px;
}

.trace-body {
  margin-top: 8px;
  background: #f8fafc;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
}

.step + .step {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
}

.step-line {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
}

.step-no {
  width: 17px;
  height: 17px;
  flex: 0 0 17px;
  border-radius: 50%;
  background: var(--accent);
  color: #fff;
  font-size: 10.5px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.tool-name {
  font-weight: 600;
  color: var(--text-main);
}

.tool-code {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 11px;
  color: #64748b;
  background: #eef2f7;
  padding: 1px 5px;
  border-radius: 3px;
}

.cost {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-sub);
}

.step-block {
  margin-top: 6px;
  padding-left: 24px;
}

.step-label {
  font-size: 11px;
  color: var(--text-sub);
}

.step-block pre {
  margin: 3px 0 0;
  padding: 7px 9px;
  background: var(--panel-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  font-family: ui-monospace, Consolas, monospace;
  font-size: 11px;
  line-height: 1.6;
  color: #334155;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 180px;
  overflow: auto;
}

.composer {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  flex: 0 0 auto;
  border-top: 1px solid var(--border);
  padding-top: 12px;
}

.composer :deep(.el-textarea__inner) {
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.6;
}
</style>
