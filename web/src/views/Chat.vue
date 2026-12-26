<template>
  <div class="chat-view">
    <header class="page-top">
      <div class="top-left">
        <button
          type="button"
          class="mobile-menu-btn"
          aria-label="打开导航菜单"
          @click="openMobileNav"
        >
          <AppIcon name="menu" :size="16" />
        </button>
        <h1 class="top-title">对话</h1>
        <span class="top-sep" aria-hidden="true"></span>
        <span class="top-meta">{{ headerMeta }}</span>
      </div>

      <div class="top-actions">
        <button
          type="button"
          class="btn btn-ghost"
          :disabled="messages.length === 0"
          @click="confirmClearChat"
        >
          <AppIcon name="trash" :size="15" />
          <span>清空对话</span>
        </button>
      </div>
    </header>

    <div class="chat-body">
      <main ref="chatBox" class="chat-scroll scroll-area" @scroll.passive="onChatScroll">
        <!-- Empty state -->
        <section v-if="messages.length === 0" class="empty-state">
          <div class="empty-head">
            <h2 class="empty-title">向知识库提问</h2>
            <p class="empty-desc">
              基于已入库文档与工具链路作答，展开执行过程即可核查检索结果与原文段落
            </p>
          </div>

          <div class="corpus-strip">
            <AppIcon name="layers" :size="15" class="corpus-strip-icon" />
            <template v-if="storeLoaded && fileCount > 0">
              <span class="tnum">当前已索引 {{ fileCount }} 份文档，共 {{ storeTotal }} 段</span>
              <RouterLink to="/knowledge" class="strip-link">管理知识库</RouterLink>
            </template>
            <template v-else-if="storeLoaded">
              <span>知识库暂无文档，问答将仅使用通用模型与内置工具</span>
              <RouterLink to="/knowledge" class="strip-link">上传文档</RouterLink>
            </template>
            <template v-else>
              <span>正在读取知识库状态…</span>
            </template>
          </div>

          <div class="preset-grid">
            <button
              v-for="(item, idx) in presets"
              :key="item.text"
              type="button"
              class="preset-card"
              @click="askPreset(item.text)"
            >
              <span class="preset-idx tnum">{{ String(idx + 1).padStart(2, '0') }}</span>
              <div class="preset-copy">
                <span class="preset-text">{{ item.text }}</span>
                <span class="preset-tag">{{ item.hint }}</span>
              </div>
              <AppIcon name="arrow-up-right" :size="15" class="preset-arrow" />
            </button>
          </div>
        </section>

        <!-- Message stream -->
        <div v-else class="msg-list">
          <template v-for="(msg, i) in messages" :key="msg.id ?? i">
            <div v-if="i === summaryBoundaryIndex" class="indent-row">
              <div class="context-note">
                <button type="button" class="context-note-head" @click="showSummary = !showSummary">
                  <AppIcon name="layers" :size="13" />
                  <span>以上 {{ summaryCount }} 条历史对话已压缩为摘要</span>
                  <span class="context-note-meta tnum">{{ summary.length }} 字 · {{ showSummary ? '收起' : '查看' }}</span>
                </button>
                <p v-if="showSummary" class="context-note-body">{{ summary }}</p>
              </div>
            </div>

            <ChatMessageItem
              :message="msg"
              :is-streaming="loading && i === messages.length - 1"
              :is-latest="i === messages.length - 1"
              :confirming-id="confirmingId"
              :can-regenerate="msg.role === 'assistant' && i === messages.length - 1"
              :disabled="loading"
              @confirm="confirmStep"
              @regenerate="regenerateLast"
              @edit-prompt="fillPrompt"
            />
          </template>

          <div v-if="compressing" class="indent-row">
            <div class="compress-pending">
              <span class="compress-dot"></span>
              <span>正在压缩上下文…</span>
            </div>
          </div>
        </div>
      </main>

      <!-- Scroll to bottom floating pill -->
      <button
        v-if="showScrollBtn && messages.length > 0"
        type="button"
        class="scroll-bottom-btn"
        aria-label="滚动到底部"
        @click="scrollToBottom(true)"
      >
        <AppIcon name="arrow-down" :size="15" />
        <span>回到底部</span>
      </button>
    </div>

    <footer class="composer-wrap">
      <div class="composer-inner">
        <div class="composer-box" :class="{ 'is-busy': loading }">
          <textarea
            ref="textareaRef"
            v-model="input"
            rows="1"
            class="composer-input"
            placeholder="输入问题，或询问已入库文档中的细节…"
            @input="resizeTextarea"
            @compositionstart="composing = true"
            @compositionend="composing = false"
            @keydown="onComposerKeydown"
          ></textarea>

          <button
            v-if="!loading"
            type="button"
            class="composer-send"
            :disabled="!input.trim()"
            aria-label="发送"
            title="发送（Enter）"
            @click="ask()"
          >
            <AppIcon name="send" :size="16" />
          </button>

          <button
            v-else
            type="button"
            class="composer-stop"
            aria-label="停止生成"
            title="停止生成"
            @click="stop"
          >
            <AppIcon name="stop" :size="12" />
            <span>停止</span>
          </button>
        </div>

        <div class="composer-meta">
          <div class="shortcut-hints">
            <span class="hint-item"><kbd class="kbd">Enter</kbd> 发送</span>
            <span class="hint-item">
              <kbd class="kbd">Shift</kbd>
              <kbd class="kbd">Enter</kbd>
              换行
            </span>
          </div>
          <span v-if="input.length > 0" class="char-count tnum">{{ input.length }} 字</span>
        </div>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import AppIcon from '@/components/AppIcon.vue'
import ChatMessageItem from '@/components/ChatMessageItem.vue'
import { useLayout } from '@/composables/useLayout'
import { useStoreInfo } from '@/composables/useStoreInfo'
import type { ChatMessage, RefItem, SseChunk, ToolStep } from '@/types/chat'

defineOptions({ name: 'ChatView' })

const STORAGE_KEY = 'chat_messages'
const SUMMARY_KEY = 'chat_summary'              // 本地保存：历史摘要文本
const SUMMARY_COUNT_KEY = 'chat_summary_count'  // 本地保存：已摘要的前缀条数

const route = useRoute()
const router = useRouter()
const { openMobileNav } = useLayout()
const { storeTotal, storeLoaded, fileEntries, fileCount, fetchStoreInfo } = useStoreInfo()

const input = ref('')
const summary = ref(localStorage.getItem(SUMMARY_KEY) ?? '')                     // 当前摘要，刷新页面后恢复
const summaryCount = ref(Number(localStorage.getItem(SUMMARY_COUNT_KEY) ?? 0))   // 已摘要到第几条，默认 0
const showSummary = ref(false)                                                   // 是否展开查看摘要正文

// 压缩分界：第一条"未被压缩"的展示消息下标；提示条就插在它上面
const summaryBoundaryIndex = computed(() => {
  if (summaryCount.value <= 0) return -1                                         // 还没压缩过，不显示
  let seen = 0                                                                   // 已数过的"会发给后端的消息"条数
  for (let i = 0; i < messages.value.length; i++) {                              // 从头遍历展示列表
    const m = messages.value[i]!
    if (m.isError || !m.content.trim()) continue                                 // 和 buildPayloadMessages 过滤规则一致
    if (seen === summaryCount.value) return i                                    // 正好数到 summaryCount 条 → 分界
    seen++
  }
  return -1                                                                      // 没找到（理论上不会）→ 不显示
})
const messages = ref<ChatMessage[]>(loadMessages())
const loading = ref(false)
const compressing = ref(false)      // 是否正在等待后端压缩历史上下文
const confirmingId = ref('')
const composing = ref(false)
const stickToBottom = ref(true)
const showScrollBtn = ref(false)

const chatBox = ref<HTMLElement | null>(null)
const textareaRef = ref<HTMLTextAreaElement | null>(null)

let controller: AbortController | null = null
let saveTimer: number | undefined

const headerMeta = computed(() => {
  if (messages.value.length > 0) {
    const turns = messages.value.filter((m) => m.role === 'user').length
    return `${turns} 轮对话 · ${messages.value.length} 条消息`
  }
  if (storeLoaded.value) {
    return fileCount.value > 0 ? `${fileCount.value} 份文档 · ${storeTotal.value} 段` : '知识库为空'
  }
  return '准备就绪'
})

const presets = computed(() => {
  const hasKito = fileEntries.value.some(([name]) => name.toUpperCase().includes('KITO'))
  if (hasKito) {
    return [
      { text: 'KITO 的企业使命是什么', hint: '知识库检索' },
      { text: '三好是哪三好', hint: '原文回溯' },
      { text: '公司靠什么立足', hint: '文档问答' },
      { text: '库里有哪些文档', hint: '工具调用' },
    ]
  }
  const firstDoc = fileEntries.value[0]?.[0]
  if (firstDoc) {
    return [
      { text: `概括《${firstDoc}》的主要内容`, hint: '知识库检索' },
      { text: `《${firstDoc}》里提到了哪些关键要点`, hint: '原文回溯' },
      { text: '库里有哪些文档', hint: '文档统计' },
      { text: '计算 (1280 + 360) * 1.15', hint: '算术工具' },
    ]
  }
  return [
    { text: '库里有哪些文档', hint: '查看索引' },
    { text: '现在服务器时间是多少', hint: 'MCP 工具' },
    { text: '计算 (1280 + 360) * 1.15', hint: '算术工具' },
    { text: '统计这段文字的字数和行数：知识库检索让回答有据可查', hint: 'MCP 工具' },
  ]
})

function genId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`
}

function loadMessages(): ChatMessage[] {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (!saved) return []
    const parsed = JSON.parse(saved)
    if (!Array.isArray(parsed)) return []

    const list: ChatMessage[] = []
    for (const raw of parsed) {
      if (!raw || (raw.role !== 'user' && raw.role !== 'assistant')) continue
      const msg: ChatMessage = {
        id: typeof raw.id === 'string' ? raw.id : genId(),
        role: raw.role,
        content: typeof raw.content === 'string' ? raw.content : '',
        thinking: typeof raw.thinking === 'string' ? raw.thinking : undefined,
        steps: Array.isArray(raw.steps) ? raw.steps : undefined,
        references: Array.isArray(raw.references) ? raw.references : undefined,
        isError: Boolean(raw.isError),
        stopped: Boolean(raw.stopped),
      }
      for (const step of msg.steps ?? []) {
        if (step.status === 'waiting' || step.status === 'running') {
          step.status = 'cancelled'
        }
      }
      list.push(msg)
    }
    return list
  } catch {
    localStorage.removeItem(STORAGE_KEY)
    return []
  }
}

function persistMessages(immediate = false) {
  if (saveTimer !== undefined) {
    clearTimeout(saveTimer)
    saveTimer = undefined
  }
  const write = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(messages.value))
    } catch {
      // Ignore quota errors gracefully
    }
  }
  if (immediate) {
    write()
  } else {
    saveTimer = window.setTimeout(write, 350)
  }
}

function resizeTextarea() {
  const el = textareaRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 180)}px`
}

function onChatScroll() {
  const el = chatBox.value
  if (!el) return
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  const nearBottom = distanceFromBottom < 72
  stickToBottom.value = nearBottom
  showScrollBtn.value = distanceFromBottom > 180
}

function scrollToBottom(smooth = false) {
  const el = chatBox.value
  if (!el) return
  stickToBottom.value = true
  showScrollBtn.value = false
  if (smooth) {
    el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  } else {
    el.scrollTop = el.scrollHeight
  }
}

function onComposerKeydown(e: KeyboardEvent) {
  if (e.key !== 'Enter' || e.shiftKey) return
  // Never submit while Chinese/Japanese/Korean IME is composing
  if (e.isComposing || composing.value || e.keyCode === 229) return
  e.preventDefault()
  ask()
}

function fillPrompt(text: string) {
  input.value = text
  nextTick(() => {
    resizeTextarea()
    textareaRef.value?.focus()
  })
}

function askPreset(text: string) {
  if (loading.value) return
  input.value = text
  ask()
}

// Merge multi-round references without losing earlier retrieval rounds
function mergeReferences(existing: RefItem[], incoming: RefItem[]): RefItem[] {
  const seen = new Set(
    existing.map((r) => `${r.meta?.filename ?? ''}:${r.meta?.chunk ?? -1}:${r.text.slice(0, 48)}`),
  )
  const merged = [...existing]
  for (const item of incoming) {
    const key = `${item.meta?.filename ?? ''}:${item.meta?.chunk ?? -1}:${item.text.slice(0, 48)}`
    if (!seen.has(key)) {
      seen.add(key)
      merged.push(item)
    }
  }
  return merged
}

// Sanitize outgoing messages so backend/LLM receives clean { role, content } pairs only
function buildPayloadMessages(list: ChatMessage[]): Array<{ role: string; content: string }> {
  return list
    .filter((m) => !m.isError && m.content.trim().length > 0)
    .map((m) => ({ role: m.role, content: m.content }))
}

// 与后端 config.MAX_HISTORY 保持一致：超过这个条数才会触发历史摘要
const HISTORY_WINDOW = 10

// 预判后端的切点 cut：超过窗口时从 len-W 开始往右找第一条 user
function estimateCut(payload: Array<{ role: string; content: string }>): number {
  if (payload.length <= HISTORY_WINDOW) return 0
  let cut = payload.length - HISTORY_WINDOW
  while (cut < payload.length && payload[cut]!.role !== 'user') cut += 1
  if (cut >= payload.length) cut = payload.length - 1
  return cut
}

async function confirmStep(step: ToolStep, approved: boolean) {
  if (!step.confirmId || confirmingId.value) return

  const confirmId = step.confirmId
  confirmingId.value = step.id
  try {
    const res = await fetch('/api/chat/confirm', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm_id: confirmId, approved }),
    })
    const data = (await res.json().catch(() => ({}))) as { ok?: boolean; error?: string }

    if (!res.ok || data.ok === false) {
      if (step.status === 'waiting') step.status = 'cancelled'
      ElMessage.warning(data.error || '该确认请求已超时或失效')
      return
    }
    if (step.status === 'waiting') {
      step.status = approved ? 'running' : 'cancelled'
    }
  } catch {
    if (step.status === 'waiting') step.status = 'cancelled'
    ElMessage.error('提交确认失败，请检查网络连接')
  } finally {
    confirmingId.value = ''
    persistMessages()
  }
}

async function ask(overridePrompt?: string) {
  const text = (overridePrompt ?? input.value).trim()
  if (!text || loading.value) return

  if (overridePrompt === undefined) {
    input.value = ''
    await nextTick()
    resizeTextarea()
  }

  const userMsg: ChatMessage = { id: genId(), role: 'user', content: text }

  // 预判这一问是否会让后端压缩旧历史；会压缩就延迟显示问题气泡
  const nextPayload = buildPayloadMessages([...messages.value, userMsg])
  const willCompress = estimateCut(nextPayload) > summaryCount.value

  if (willCompress) {
    await streamAssistantReply(userMsg)      // 先显示“正在压缩上下文…”，压缩完成后才放出问题
  } else {
    messages.value.push(userMsg)             // 普通场景仍是先显示问题
    await streamAssistantReply()
  }
}

async function regenerateLast() {
  if (loading.value || messages.value.length < 2) return
  const last = messages.value[messages.value.length - 1]
  if (last?.role === 'assistant') {
    messages.value.pop()
  }
  await streamAssistantReply()
}

async function streamAssistantReply(pendingUser?: ChatMessage) {
  // 压缩状态下把待发送的用户问题也算进去，这样预判和发送的 payload 一致
  const payloadMessages = buildPayloadMessages(
    pendingUser ? [...messages.value, pendingUser] : messages.value,
  )
  if (payloadMessages.length === 0) return

  let reply: ChatMessage | null = null           // 助手占位：压缩模式下要等摘要完成才创建
  const getReply = (): ChatMessage | null => reply   // 通过函数读取，避免 TS 把 reply 窄化成 null

  // 创建助手占位；压缩模式下同时才把用户问题气泡放出来
  function ensureReply(): ChatMessage {
    if (reply) return reply
    if (pendingUser) messages.value.push(pendingUser)
    messages.value.push({
      id: genId(),
      role: 'assistant',
      content: '',
      thinking: '',
      references: [],
      steps: [],
    })
    reply = messages.value[messages.value.length - 1]!
    compressing.value = false
    return reply
  }

  if (pendingUser) {
    compressing.value = true                     // 先显示“正在压缩上下文…”
  } else {
    ensureReply()                                // 普通场景立刻放占位气泡（旧行为）
  }

  loading.value = true
  stickToBottom.value = true
  controller = new AbortController()
  let shouldRefreshStore = false

  await nextTick()
  scrollToBottom()
  persistMessages(true)

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: payloadMessages,        // 完整历史，后端自己切窗口
        summary: summary.value,           // 上次摘要
        summary_count: summaryCount.value // 上次摘要到了第几条
      }),
      signal: controller.signal,
    })

    if (!res.ok) {
      const errData = (await res.json().catch(() => ({}))) as { detail?: string; error?: string }
      throw new Error(errData.detail || errData.error || `请求失败（HTTP ${res.status}）`)
    }

    if (!res.body) throw new Error('响应流为空')

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const data = line.slice(6).trim()
        if (!data || data === '[DONE]') continue

        try {
          const json = JSON.parse(data) as SseChunk

          if (json.type === 'summary') {                   // 后端压缩完成：先更新摘要
            summary.value = json.text ?? ''                // 新摘要正文
            summaryCount.value = json.count ?? 0           // 已摘要到的条数
            localStorage.setItem(SUMMARY_KEY, summary.value)             // 写本地，刷新后还在
            localStorage.setItem(SUMMARY_COUNT_KEY, String(summaryCount.value))
            ensureReply()                                  // 压缩完成 → 这时才放出用户问题与占位气泡
            continue                                       // 这一帧不改气泡，继续读下一帧
          }

          const r = ensureReply()                          // 其余所有帧都保证占位已存在

          if (json.error) {
            r.content = json.error
            r.isError = true
            for (const s of r.steps ?? []) {
              if (s.status === 'running') s.status = 'failed'
              else if (s.status === 'waiting') s.status = 'cancelled'
            }
            continue
          }

          if (json.type === 'references') {
            r.references = mergeReferences(r.references ?? [], json.items ?? [])
            continue
          }

          if (json.type === 'tool_call') {
            r.steps = r.steps ?? []
            r.steps.push({
              id: json.id ?? genId(),
              name: json.name ?? '未知工具',
              args: json.args ?? {},
              status: 'running',
            })
            continue
          }

          if (json.type === 'tool_confirm') {
            const step = r.steps?.find((s) => s.id === json.tool_call_id)
            if (step) {
              step.status = 'waiting'
              step.confirmId = json.id
            }
            continue
          }

          if (json.type === 'tool_result') {
            const step = r.steps?.find((s) => s.id === json.id)
            if (step) {
              step.status = json.cancelled ? 'cancelled' : json.ok ? 'done' : 'failed'
              step.ms = json.ms
              if (step.name === 'delete_document' && json.ok && !json.cancelled) {
                shouldRefreshStore = true
              }
            }
            continue
          }

          const delta = json.choices?.[0]?.delta
          if (delta?.reasoning_content) {
            r.thinking = (r.thinking ?? '') + delta.reasoning_content
          }
          if (delta?.content) {
            r.content += delta.content
          }
        } catch {
          // Ignore malformed partial JSON frame
        }
      }

      if (stickToBottom.value) {
        await nextTick()
        scrollToBottom()
      }
      persistMessages()
    }

    if (!getReply()) ensureReply()               // 流结束却没有任何帧：至少把问题和占位补上
  } catch (err) {
    const cur = getReply()
    if ((err as Error).name === 'AbortError') {
      if (cur) {
        cur.stopped = true
        if (!cur.content.trim()) {
          cur.content = ''
        }
      } else if (pendingUser && messages.value.length > 0) {
        // 压缩期间用户点了停止：问题还没显示过，补回列表，避免输入丢失
        const r = ensureReply()
        r.stopped = true
      }
    } else {
      const r = ensureReply()
      const errMsg = (err as Error).message || '网络异常，无法连接到后端服务'
      if (!r.content.trim()) {
        r.content = errMsg
        r.isError = true
      } else {
        r.content += `\n\n> 请求中断：${errMsg}`
      }
    }
  } finally {
    compressing.value = false
    const cur = getReply()
    if (cur) {
      for (const s of cur.steps ?? []) {
        if (s.status === 'running') s.status = 'failed'
        else if (s.status === 'waiting') s.status = 'cancelled'
      }
    }
    confirmingId.value = ''
    controller = null
    loading.value = false
    persistMessages(true)
    if (shouldRefreshStore) {
      fetchStoreInfo()
    }
  }
}

function stop() {
  controller?.abort()
}

async function confirmClearChat() {
  if (messages.value.length === 0) return

  try {
    await ElMessageBox.confirm('清空后将删除当前会话记录，是否继续？', '清空对话', {
      confirmButtonText: '清空',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  controller?.abort()
  messages.value = []
  summary.value = ''                               // 清空摘要文本
  summaryCount.value = 0                           // 计数归零
  localStorage.removeItem(STORAGE_KEY)
  localStorage.removeItem(SUMMARY_KEY)             // 清掉摘要存储
  localStorage.removeItem(SUMMARY_COUNT_KEY)       // 清掉计数存储
  stickToBottom.value = true
  showScrollBtn.value = false
}

// Pick up prompt handed over from Knowledge page or SideNav document shortcut
watch(
  () => route.query.prompt,
  (q) => {
    if (typeof q === 'string' && q.trim()) {
      fillPrompt(q.trim())
      router.replace({ path: '/', query: {} })
    }
  },
  { immediate: true },
)

onMounted(async () => {
  await nextTick()
  if (messages.value.length > 0) {
    scrollToBottom()
  }
  resizeTextarea()
})

onUnmounted(() => {
  controller?.abort()
  if (saveTimer !== undefined) clearTimeout(saveTimer)
})
</script>

<style scoped lang="scss">
.indent-row {
  width: 100%;
  max-width: 820px;
  margin: 0 auto;
  padding-left: 40px; /* 28px 头像 + 12px 间距：与 AI 气泡左边缘对齐 */
  box-sizing: border-box;
}

.compress-pending {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 2px;
  font-size: 13px;
  color: var(--text-secondary);
}

.compress-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  animation: compressPulse 1s ease-in-out infinite;
}

@keyframes compressPulse {
  0%,
  100% {
    opacity: 0.35;
  }

  50% {
    opacity: 1;
  }
}

.context-note {
  margin: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.context-note-head {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border: 0;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.context-note-meta {
  margin-left: auto;
  color: var(--text-muted);
}

.context-note-body {
  margin: 0;
  padding: 0 12px 11px;
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.chat-body {
  flex: 1;
  min-height: 0;
  position: relative;
  display: flex;
  flex-direction: column;
}

.chat-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 28px 24px 20px;
  display: flex;
  flex-direction: column;
}

/* ---------- Empty state ---------- */
.empty-state {
  width: 100%;
  max-width: 680px;
  margin: auto;
  padding: 24px 0 32px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.empty-head {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.empty-title {
  font-size: 28px;
  font-weight: 500;
  line-height: 1.2;
  color: var(--text-primary);
}

.empty-desc {
  font-size: 14px;
  line-height: 1.6;
  color: var(--text-secondary);
}

.corpus-strip {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 13px;
  color: var(--text-secondary);
}

.corpus-strip-icon {
  color: var(--accent);
}

.strip-link {
  margin-left: auto;
  font-size: 13px;
  color: var(--accent-text);
  text-decoration: none;

  &:hover {
    text-decoration: underline;
    text-underline-offset: 3px;
  }
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.preset-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  color: var(--text-primary);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease),
    transform var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface-raised);
    border-color: var(--border-strong);

    .preset-arrow {
      color: var(--accent);
    }
  }

  &:active {
    transform: scale(0.99);
  }
}

.preset-idx {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
  padding-top: 2px;
  flex-shrink: 0;
}

.preset-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.preset-text {
  font-size: 14px;
  font-weight: 400;
  line-height: 1.45;
  color: var(--text-primary);
  word-break: break-word;
}

.preset-tag {
  font-size: 12px;
  color: var(--text-muted);
}

.preset-arrow {
  color: var(--text-muted);
  flex-shrink: 0;
  margin-top: 2px;
  transition: color var(--dur-fast) var(--ease);
}

/* ---------- Message list ---------- */
.msg-list {
  display: flex;
  flex-direction: column;
  gap: 24px;
  width: 100%;
  padding-bottom: 12px;
}

/* ---------- Scroll-to-bottom button ---------- */
.scroll-bottom-btn {
  position: absolute;
  left: 50%;
  bottom: 12px;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--surface-raised);
  color: var(--text-primary);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
  transition: background-color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface-hover);
    border-color: rgba(238, 236, 230, 0.22);
  }
}

/* ---------- Composer ---------- */
.composer-wrap {
  flex-shrink: 0;
  padding: 12px 24px 16px;
  border-top: 1px solid var(--border);
  background: var(--bg);
}

.composer-inner {
  max-width: 820px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.composer-box {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 8px 8px 8px 16px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  transition: border-color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

  &:focus-within {
    border-color: var(--border-focus);
  }
}

.composer-input {
  flex: 1;
  min-width: 0;
  min-height: 24px;
  max-height: 180px;
  padding: 6px 0;
  border: none;
  background: transparent;
  color: var(--text-primary);
  font-family: inherit;
  font-size: 14px;
  line-height: 1.6;
  resize: none;
  overflow-y: auto;

  &::placeholder {
    color: var(--text-muted);
  }

  &:focus-visible {
    outline: none;
  }
}

.composer-send,
.composer-stop {
  flex-shrink: 0;
  height: 36px;
  border-radius: var(--radius-md);
  cursor: pointer;
  font-family: inherit;
  transition: background-color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease),
    opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);

  &:active:not(:disabled) {
    transform: scale(0.97);
  }
}

.composer-send {
  width: 36px;
  border: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--accent);
  color: var(--accent-ink);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.2);

  &:hover:not(:disabled) {
    background: var(--accent-hover);
  }

  &:disabled {
    background: var(--surface-raised);
    color: var(--text-muted);
    box-shadow: none;
    cursor: not-allowed;
  }
}

.composer-stop {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 12px;
  border: 1px solid var(--danger-border);
  background: var(--danger-subtle);
  color: var(--danger);
  font-size: 13px;

  &:hover {
    background: rgba(229, 100, 88, 0.2);
  }
}

.composer-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 4px;
}

.shortcut-hints {
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 12px;
  color: var(--text-muted);
}

.hint-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.char-count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

@media (max-width: 720px) {
  .chat-scroll {
    padding: 20px 16px 16px;
  }

  .composer-wrap {
    padding: 10px 16px 14px;
  }

  .empty-title {
    font-size: 24px;
  }

  .preset-grid {
    grid-template-columns: 1fr;
  }

  .shortcut-hints {
    gap: 12px;
  }
}
</style>
