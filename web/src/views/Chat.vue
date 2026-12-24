<template>
  <div class="chat-page">
    <SideNav />

    <div class="chat-main">
      <header class="page-top">
        <div class="top-info">
          <span class="top-eyebrow">CHAT</span>
          <h2 class="top-title">对话</h2>
          <span class="top-meta">{{ messages.length }} 条消息</span>
        </div>
        <button class="ghost-btn" type="button" @click="clearChat">
          <el-icon><Delete /></el-icon>
          <span>清空对话</span>
        </button>
      </header>

      <main class="chat" ref="chatBox">
        <div v-if="messages.length === 0" class="empty">
          <div class="empty-mark">◈</div>
          <p class="empty-eyebrow">KNOWLEDGE ASSISTANT</p>
          <h3 class="empty-title">开始一段对话</h3>
          <p class="empty-sub">基于已入库文档回答，每条答案都能回溯到原文段落</p>

          <div class="suggest-list">
            <button
              v-for="q in presets"
              :key="q"
              type="button"
              class="suggest-chip"
              @click="askPreset(q)"
            >
              {{ q }}
            </button>
          </div>

          <p class="empty-tip">Enter 发送 · Shift + Enter 换行</p>
        </div>

        <template v-for="(msg, i) in messages" :key="i">
          <div v-if="msg.role === 'user'" class="row user">
            <div class="bubble user-bubble">{{ msg.content }}</div>
          </div>

          <template v-else>
            <details
              v-if="msg.steps?.length || msg.thinking"
              class="thinking-box"
              :open="loading && i === messages.length - 1"
            >
              <summary>
                执行过程
                <template v-if="msg.steps?.length">· {{ msg.steps.length }} 个工具</template>
              </summary>

              <div v-if="msg.steps?.length" class="tool-steps">
                <div
                  v-for="step in msg.steps"
                  :key="step.id"
                  class="tool-step"
                  :class="`is-${step.status}`"
                >
                  <span class="tool-dot"></span>
                  <span class="tool-name">{{ step.name }}</span>
                  <span class="tool-args">{{ toolArgText(step.args) }}</span>
                  <span class="tool-state">
                    <template v-if="step.status === 'running'">调用中…</template>
                    <template v-else-if="step.status === 'done'">完成 {{ formatMs(step.ms) }}</template>
                    <template v-else>失败 {{ formatMs(step.ms) }}</template>
                  </span>
                </div>
              </div>

              <div v-else class="thinking-body">{{ msg.thinking }}</div>
            </details>

            <div class="row ai">
              <span class="ai-avatar">◈</span>
              <div class="bubble ai-bubble" :class="{ 'bubble-error': msg.isError }">
                <template v-if="msg.isError">{{ msg.content }}</template>
                <div v-else-if="msg.content" class="md-body" v-html="renderMarkdown(msg.content)"></div>
                <span v-else class="thinking-hint">正在思考</span>
                <span v-if="loading && i === messages.length - 1 && msg.content" class="cursor"></span>
              </div>
            </div>

            <details v-if="msg.references?.length" class="refs-box">
              <summary>参考来源 · {{ msg.references.length }} 段</summary>
              <div class="refs-list">
                <div v-for="(r, ri) in msg.references" :key="ri" class="ref-item">
                  <span class="ref-idx">{{ String(ri + 1).padStart(2, '0') }}</span>
                  <div class="ref-body">
                    <div class="ref-src">
                      <span v-if="r.meta?.filename" class="ref-file">{{ r.meta.filename }}</span>
                      <span v-if="r.meta?.chunk !== undefined" class="ref-loc">
                        第 {{ r.meta.chunk + 1 }} 段<template v-if="r.meta.total"> / 共 {{ r.meta.total }} 段</template>
                      </span>
                      <span class="ref-score">{{ r.score.toFixed(3) }}</span>
                    </div>
                    <div class="ref-text">{{ r.text }}</div>
                  </div>
                </div>
              </div>
            </details>
          </template>
        </template>
      </main>

      <footer class="input-bar">
        <div class="composer">
          <textarea
            v-model="input"
            rows="1"
            placeholder="输入你的问题…"
            @keydown.enter.exact.prevent="ask"
          ></textarea>

          <button
            v-if="!loading"
            type="button"
            class="send-btn"
            :disabled="!input.trim()"
            title="发送（Enter）"
            @click="ask"
          >
            <el-icon><Promotion /></el-icon>
          </button>
          <button v-else type="button" class="stop-btn" title="停止生成" @click="stop">
            <span class="stop-square"></span>
            停止
          </button>
        </div>
        <div class="input-hint">Enter 发送 · Shift + Enter 换行</div>
      </footer>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import hljs from 'highlight.js'
import 'highlight.js/styles/github-dark.min.css'

import SideNav from '@/components/SideNav.vue'
import type { ChatMessage, SseChunk } from '@/types/chat'

// ---------- 状态 ----------
const input = ref('')
const messages = ref<ChatMessage[]>(loadMessages())
const loading = ref(false)
const chatBox = ref<HTMLElement | null>(null)
let controller: AbortController | null = null

// 空状态下的示例问题，点一下直接发送，顺便演示检索与工具
const presets = [
  'KITO 的企业使命是什么',
  '三好是哪三好',
  '公司靠什么立足',
  '库里有哪些文档',
]

// 从 localStorage 恢复历史，首次进来是空数组
function loadMessages(): ChatMessage[] {
  const saved = localStorage.getItem('chat_messages')
  return saved ? (JSON.parse(saved) as ChatMessage[]) : []
}

// Markdown 渲染 + XSS 过滤
function renderMarkdown(text: string): string {
  if (!text) return ''
  const html = marked.parse(text) as string
  return DOMPurify.sanitize(html, { ADD_ATTR: ['target'] })
}

// 把工具参数压成一行显示：优先 query，其次 expression，其他直接 JSON
function toolArgText(args?: Record<string, unknown>): string {
  if (!args) return ''
  if ('query' in args) return String(args.query)
  if ('expression' in args) return String(args.expression)
  return JSON.stringify(args)
}

// 毫秒转秒：7745 → "7.7s"；没有耗时返回空串
function formatMs(ms?: number): string {
  if (ms === undefined) return ''
  return (ms / 1000).toFixed(1) + 's'
}

// 点示例问题：填入输入框并直接发送
function askPreset(text: string) {
  if (loading.value) return
  input.value = text
  ask()
}

// 发送并接收流式回答
async function ask() {
  if (!input.value.trim() || loading.value) return

  const text = input.value
  input.value = ''

  messages.value.push({ role: 'user', content: text })
  messages.value.push({ role: 'assistant', content: '', thinking: '', references: [], steps: [] })

  // 持有刚 push 的那条 AI 消息，后面直接改它（避开索引访问的类型问题）
  const reply = messages.value[messages.value.length - 1]!

  loading.value = true
  controller = new AbortController()

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: messages.value.slice(0, -1) }),
      signal: controller.signal,
    })

    // res.body 的类型是 ReadableStream | null，先排掉 null
    if (!res.body) throw new Error('响应没有 body')

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? '' // pop 可能返回 undefined

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue

        const data = line.slice(6).trim()
        if (data === '[DONE]') continue

        try {
          const json = JSON.parse(data) as SseChunk

          // 后端推的错误
          if (json.error) {
            reply.content = '❌ ' + json.error
            reply.isError = true
            for (const s of reply.steps ?? []) {
              if (s.status === 'running') s.status = 'failed'
            }
            continue
          }

          // 引用来源
          if (json.type === 'references') {
            reply.references = json.items ?? []
            continue
          }

          if (json.type === 'tool_call') {
            reply.steps = reply.steps ?? []
            reply.steps.push({
              id: json.id ?? '',
              name: json.name ?? '未知工具',
              args: json.args ?? {},
              status: 'running',
            })
            const argText = toolArgText(json.args)
            reply.thinking = (reply.thinking ?? '') + `\n[调用工具] ${json.name}(${argText})\n`
            continue
          }

          if (json.type === 'tool_result') {
            const step = reply.steps?.find((s) => s.id === json.id)
            if (step) {
              step.status = json.ok ? 'done' : 'failed'
              step.ms = json.ms
            }
            continue
          }

          const delta = json.choices?.[0]?.delta
          if (delta?.reasoning_content) {
            reply.thinking = (reply.thinking ?? '') + delta.reasoning_content
          }
          if (delta?.content) {
            reply.content += delta.content
          }
        } catch {
          // 半截 JSON，忽略这帧
        }
      }
    }
  } catch (err) {
    // TS 里 catch 到的是 unknown，要断言才能取属性
    if ((err as Error).name === 'AbortError') {
      reply.content += '\n\n[已停止]'
    } else {
      reply.content += '\n\n❌ ' + (err as Error).message
    }
  } finally {
    for (const s of reply.steps ?? []) {
      if (s.status === 'running') s.status = 'failed'
    }
    controller = null
    loading.value = false
  }
}

// 停止生成
function stop() {
  controller?.abort()
}

// 清空对话
function clearChat() {
  messages.value = []
  localStorage.removeItem('chat_messages')
}

// 消息变化时：滚到底部 + 存本地 + 代码高亮
watch(
  messages,
  async () => {
    await nextTick()

    if (chatBox.value) {
      chatBox.value.scrollTop = chatBox.value.scrollHeight
    }

    localStorage.setItem('chat_messages', JSON.stringify(messages.value))

    chatBox.value?.querySelectorAll('pre code:not(.hljs)').forEach((el) => {
      hljs.highlightElement(el as HTMLElement)
    })
  },
  { deep: true }, // 必须 deep，否则监听不到数组内部对象的变化
)
</script>

<style lang="scss">
.chat-page {
  width: 100%;
  height: 100vh;
  background:
    radial-gradient(1100px 520px at 88% -12%, rgba(240, 179, 92, .07), transparent 62%),
    radial-gradient(800px 480px at -8% 108%, rgba(240, 179, 92, .035), transparent 60%),
    var(--bg);
  display: flex;
  overflow: hidden;
}

.chat-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

/* ---------- 消息滚动区 ---------- */
.chat {
  flex: 1;
  overflow-y: auto;
  padding: 30px 28px 14px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  scroll-behavior: smooth;

  /* 所有子项统一收进 860px 的内容栏，宽屏下不再拉得很散 */
  > * {
    width: 100%;
    max-width: 860px;
    margin-left: auto;
    margin-right: auto;
  }

  &::-webkit-scrollbar {
    width: 8px;
  }

  &::-webkit-scrollbar-thumb {
    background: var(--line-2);
    border: 2px solid var(--bg);
    border-radius: 4px;
  }

  &::-webkit-scrollbar-track {
    background: transparent;
  }
}

/* ---------- 空状态 ---------- */
.empty {
  margin: auto;
  padding: 36px 0;
  max-width: 620px;
  text-align: center;
}

.empty-mark {
  width: 56px;
  height: 56px;
  margin: 0 auto 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--accent-line);
  border-radius: 16px;
  background: var(--accent-dim);
  color: var(--accent);
  font-size: 22px;
  box-shadow: 0 0 42px var(--accent-glow), inset 0 1px 0 rgba(255, 255, 255, .06);
}

.empty-eyebrow {
  margin-bottom: 10px;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: .18em;
  color: var(--accent);
  opacity: .75;
}

.empty-title {
  margin-bottom: 10px;
  font-size: 22px;
  font-weight: 600;
  letter-spacing: .01em;
  color: var(--text);
}

.empty-sub {
  margin-bottom: 26px;
  font-size: 13px;
  color: var(--text-2);
}

.suggest-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-bottom: 24px;
}

.suggest-chip {
  padding: 8px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-2);
  font-family: inherit;
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color .18s, color .18s, background .18s, transform .18s;

  &:hover {
    border-color: var(--accent-line);
    background: var(--accent-dim);
    color: var(--accent-2);
    transform: translateY(-1px);
  }
}

.empty-tip {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: .04em;
  color: var(--text-3);
}

/* ---------- 消息行 ---------- */
.row {
  display: flex;
  animation: rise .32s cubic-bezier(.2, .8, .3, 1) both;

  &.user {
    justify-content: flex-end;
  }

  &.ai {
    justify-content: flex-start;
    align-items: flex-start;
    gap: 10px;
  }
}

@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(8px);
  }

  to {
    opacity: 1;
    transform: none;
  }
}

.ai-avatar {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  margin-top: 3px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--accent-line);
  border-radius: 9px;
  background: var(--accent-dim);
  color: var(--accent);
  font-size: 13px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, .05);
}

.bubble {
  max-width: 78%;
  padding: 12px 16px;
  border-radius: 16px;
  font-size: 14px;
  line-height: 1.78;
  white-space: pre-wrap;
  word-break: break-word;
}

.user-bubble {
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  color: #1b1205;
  font-weight: 500;
  border-bottom-right-radius: 5px;
  box-shadow: 0 6px 22px -10px rgba(240, 179, 92, .55);
}

.ai-bubble {
  max-width: calc(78% - 38px);
  background: linear-gradient(180deg, #18181c 0%, #141418 100%);
  border: 1px solid var(--line);
  color: var(--text);
  border-top-left-radius: 5px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, .025);
}

.bubble-error {
  background: rgba(242, 115, 95, .07);
  border-color: rgba(242, 115, 95, .3);
  color: var(--danger);
}

.thinking-hint {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-3);
  animation: breathe 1.6s ease-in-out infinite;
}

@keyframes breathe {

  0%,
  100% {
    opacity: .45;
  }

  50% {
    opacity: 1;
  }
}

/* ---------- 执行过程 ---------- */
.thinking-box {
  background: transparent;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px 14px;
  font-size: 12.5px;
  color: var(--text-2);
  transition: border-color .18s;

  &:hover {
    border-color: var(--line-2);
  }

  summary {
    display: flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: .1em;
    color: var(--text-3);
    user-select: none;
    list-style: none;

    &::-webkit-details-marker {
      display: none;
    }

    &::before {
      content: '▸';
      font-size: 10px;
    }
  }

  &[open] summary::before {
    content: '▾';
  }
}

.thinking-body {
  margin-top: 9px;
  padding-top: 9px;
  border-top: 1px solid var(--line);
  line-height: 1.85;
  white-space: pre-wrap;
  color: var(--text-2);
}

.tool-steps {
  margin-top: 9px;
  padding-top: 9px;
  border-top: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.tool-step {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--text-2);
}

.tool-dot {
  flex-shrink: 0;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-3);
}

.tool-step.is-running .tool-dot {
  background: var(--accent);
  animation: toolPulse 1s ease-in-out infinite;
}

.tool-step.is-done .tool-dot {
  background: #5bc98c;
}

.tool-step.is-failed .tool-dot {
  background: var(--danger);
}

@keyframes toolPulse {

  0%,
  100% {
    opacity: .35;
  }

  50% {
    opacity: 1;
  }
}

.tool-name {
  flex-shrink: 0;
  color: var(--text);
}

.tool-args {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-3);
}

.tool-state {
  flex-shrink: 0;
  margin-left: auto;
  color: var(--text-3);
}

.tool-step.is-done .tool-state {
  color: #5bc98c;
}

.tool-step.is-failed .tool-state {
  color: var(--danger);
}

/* ---------- 打字光标 ---------- */
.cursor {
  display: inline-block;
  width: 7px;
  height: 15px;
  margin-left: 3px;
  border-radius: 1px;
  background: var(--accent);
  vertical-align: -2px;
  animation: blink 1s steps(2) infinite;
}

@keyframes blink {

  0%,
  50% {
    opacity: 1;
  }

  51%,
  100% {
    opacity: 0;
  }
}

/* ---------- 输入区 ---------- */
.input-bar {
  flex-shrink: 0;
  padding: 10px 28px 16px;
}

.composer {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  max-width: 860px;
  margin: 0 auto;
  padding: 8px 8px 8px 18px;
  background: var(--surface);
  border: 1px solid var(--line-2);
  border-radius: 18px;
  box-shadow: 0 10px 30px -18px rgba(0, 0, 0, .9), inset 0 1px 0 rgba(255, 255, 255, .03);
  transition: border-color .18s, box-shadow .18s;

  &:focus-within {
    border-color: var(--accent-line);
    box-shadow: 0 0 0 3px var(--accent-dim), 0 10px 30px -18px rgba(0, 0, 0, .9);
  }
}

.composer textarea {
  flex: 1;
  min-width: 0;
  min-height: 24px;
  max-height: 160px;
  padding: 8px 0;
  border: none;
  outline: none;
  background: transparent;
  color: var(--text);
  font-family: inherit;
  font-size: 14px;
  line-height: 1.6;
  resize: none;

  &::placeholder {
    color: var(--text-3);
  }
}

.send-btn,
.stop-btn {
  flex-shrink: 0;
  height: 36px;
  border: none;
  cursor: pointer;
  font-family: inherit;
  transition: transform .15s, box-shadow .15s, opacity .15s, background .15s;
}

.send-btn {
  width: 36px;
  padding: 0;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent), var(--accent-2));
  color: #1b1205;
  font-size: 16px;

  &:hover:not(:disabled) {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px -6px rgba(240, 179, 92, .65);
  }

  &:disabled {
    opacity: .3;
    cursor: not-allowed;
  }
}

.stop-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 0 14px;
  border: 1px solid var(--line-2);
  border-radius: 999px;
  background: var(--surface-2);
  color: var(--text);
  font-size: 12.5px;

  &:hover {
    background: var(--surface-3);
  }
}

.stop-square {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  background: var(--danger);
}

.input-hint {
  max-width: 860px;
  margin: 9px auto 0;
  padding: 0 6px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: .03em;
  color: var(--text-3);
}

/* ---------- 参考来源 ---------- */
.refs-box {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 12px 15px;
  font-size: 12.5px;
  color: var(--text-2);

  summary {
    display: flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: .1em;
    color: var(--accent);
    opacity: .9;
    user-select: none;
    list-style: none;

    &::-webkit-details-marker {
      display: none;
    }

    &::before {
      content: '▸';
      font-size: 10px;
    }
  }

  &[open] summary::before {
    content: '▾';
  }
}

.refs-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.ref-item {
  display: flex;
  gap: 12px;
  padding: 11px 13px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  border-radius: 10px;
  transition: border-color .18s, background .18s;

  &:hover {
    border-color: var(--line-2);
    background: var(--surface-3);
  }
}

.ref-idx {
  flex-shrink: 0;
  padding-top: 2px;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: .04em;
  color: var(--accent);
  opacity: .75;
}

.ref-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ref-src {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11px;
}

.ref-file {
  color: var(--accent-2);
  font-weight: 500;
}

.ref-loc {
  color: var(--text-3);
}

.ref-score {
  margin-left: auto;
  padding: 1px 7px;
  border: 1px solid var(--line-2);
  border-radius: 999px;
  background: var(--bg);
  color: var(--text-2);
  font-size: 10px;
}

.ref-text {
  min-width: 0;
  max-height: 110px;
  overflow-y: auto;
  color: var(--text-2);
  line-height: 1.72;
  white-space: pre-wrap;
}

/* ---------- Markdown ---------- */
.md-body {
  white-space: normal;

  :first-child {
    margin-top: 0;
  }

  :last-child {
    margin-bottom: 0;
  }

  p {
    margin: 0 0 10px;
  }

  h1,
  h2,
  h3 {
    margin: 18px 0 9px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--text);
  }

  h1 {
    font-size: 18px;
  }

  h2 {
    font-size: 16px;
  }

  h3 {
    font-size: 14.5px;
  }

  ul,
  ol {
    margin: 0 0 10px;
    padding-left: 20px;
  }

  li {
    margin: 5px 0;
  }

  code {
    padding: 1px 6px;
    border: 1px solid var(--line);
    border-radius: 5px;
    background: var(--surface-3);
    color: var(--accent-2);
    font-family: var(--font-mono);
    font-size: 12.5px;
  }

  pre {
    margin: 0 0 12px;
    padding: 13px 15px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: var(--bg);
    overflow-x: auto;

    code {
      padding: 0;
      border: none;
      background: none;
      color: var(--text);
      font-size: 12.5px;
      line-height: 1.7;
    }
  }

  blockquote {
    margin: 0 0 10px;
    padding-left: 13px;
    border-left: 2px solid var(--line-2);
    color: var(--text-2);
  }

  table {
    width: 100%;
    border-collapse: collapse;
    margin: 0 0 12px;
    font-size: 13px;
  }

  th,
  td {
    padding: 7px 11px;
    border: 1px solid var(--line);
    text-align: left;
  }

  th {
    background: var(--surface-3);
    font-weight: 600;
    color: var(--text);
  }

  a {
    color: var(--accent);
    text-decoration: none;
    border-bottom: 1px solid var(--accent-line);

    &:hover {
      border-bottom-color: var(--accent);
    }
  }
}

/* ---------- 窄屏 ---------- */
@media (max-width: 720px) {
  .chat {
    padding: 22px 16px 10px;
  }

  .input-bar {
    padding: 10px 16px 14px;
  }

  .bubble {
    max-width: 88%;
  }

  .ai-bubble {
    max-width: calc(88% - 38px);
  }
}
</style>
