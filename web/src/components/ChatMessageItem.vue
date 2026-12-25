<template>
  <article v-if="message.role === 'user'" class="msg-row is-user">
    <div class="user-col">
      <div class="user-bubble">{{ message.content }}</div>
      <div class="row-actions is-right">
        <button type="button" class="action-btn" @click="copyMessage">
          <AppIcon :name="copied ? 'check' : 'copy'" :size="13" />
          <span>{{ copied ? '已复制' : '复制' }}</span>
        </button>
        <button
          v-if="!disabled"
          type="button"
          class="action-btn"
          @click="emit('editPrompt', message.content)"
        >
          <AppIcon name="edit" :size="13" />
          <span>编辑</span>
        </button>
      </div>
    </div>
  </article>

  <article v-else class="msg-row is-ai">
    <div class="ai-mark" aria-hidden="true">
      <AppIcon name="brand" :size="15" />
    </div>

    <div class="ai-col">
      <!-- Prominent inline approval banner for dangerous tool confirmations -->
      <div
        v-for="step in waitingSteps"
        :key="`confirm-${step.id}`"
        class="confirm-banner"
        :class="{ 'is-danger': isDangerousTool(step.name) }"
        role="alertdialog"
        aria-label="工具执行确认"
      >
        <div class="confirm-head">
          <AppIcon name="shield-alert" :size="16" class="confirm-icon" />
          <div class="confirm-title-wrap">
            <span class="confirm-title">
              {{ isDangerousTool(step.name) ? '确认危险操作' : '确认工具调用' }}
            </span>
            <span class="confirm-fn">{{ getToolLabel(step.name) }} · {{ step.name }}</span>
          </div>
        </div>

        <div v-if="Object.keys(step.args || {}).length" class="confirm-args">
          <div v-for="(val, key) in step.args" :key="key" class="confirm-arg-row">
            <span class="confirm-arg-key">{{ key }}</span>
            <span class="confirm-arg-val">{{ formatArgValue(val) }}</span>
          </div>
        </div>

        <p class="confirm-desc">
          {{
            isDangerousTool(step.name)
              ? '该操作将永久移除知识库中的对应文档片段，请核对参数后决定是否继续。'
              : '模型请求执行此工具，请确认是否允许继续。'
          }}
        </p>

        <div class="confirm-actions">
          <button
            type="button"
            class="btn btn-secondary confirm-action-btn"
            :disabled="confirmingId === step.id"
            @click="emit('confirm', step, false)"
          >
            拒绝
          </button>
          <button
            type="button"
            class="btn confirm-action-btn"
            :class="isDangerousTool(step.name) ? 'btn-danger-outline' : 'btn-primary'"
            :disabled="confirmingId === step.id"
            @click="emit('confirm', step, true)"
          >
            {{ confirmingId === step.id ? '提交中…' : '允许执行' }}
          </button>
        </div>
      </div>

      <!-- Tool trace & reasoning panel -->
      <section v-if="hasTrace" class="trace-panel">
        <button
          type="button"
          class="trace-toggle"
          :aria-expanded="traceOpen"
          @click="toggleTrace"
        >
          <AppIcon :name="traceOpen ? 'chevron-down' : 'chevron-right'" :size="14" />
          <AppIcon name="terminal" :size="14" class="trace-lead-icon" />
          <span class="trace-label">执行过程</span>
          <span class="trace-summary tnum">{{ traceSummary }}</span>
        </button>

        <div v-if="traceOpen" class="trace-body">
          <div v-if="message.steps?.length" class="tool-list">
            <div
              v-for="step in message.steps"
              :key="step.id"
              class="tool-row"
              :class="`is-${step.status}`"
            >
              <span class="tool-dot"></span>
              <span class="tool-title">{{ getToolLabel(step.name) }}</span>
              <span class="tool-fn">{{ step.name }}</span>
              <span v-if="formatToolArgs(step.args)" class="tool-args" :title="formatToolArgs(step.args)">
                {{ formatToolArgs(step.args) }}
              </span>
              <span class="tool-status tnum">{{ stepStatusText(step) }}</span>
            </div>
          </div>

          <div v-if="cleanThinking" class="thinking-block">
            <div class="thinking-heading">推理过程</div>
            <div class="thinking-text">{{ cleanThinking }}</div>
          </div>
        </div>
      </section>

      <!-- Main answer / error / pending state -->
      <div v-if="message.isError" class="error-card" role="alert">
        <div class="error-body">
          <AppIcon name="alert-circle" :size="16" class="error-icon" />
          <span class="error-text">{{ cleanErrorText }}</span>
        </div>
        <button
          v-if="canRegenerate && !disabled"
          type="button"
          class="btn btn-secondary error-retry-btn"
          @click="emit('regenerate')"
        >
          <AppIcon name="refresh" :size="13" />
          <span>重试</span>
        </button>
      </div>

      <div v-else class="ai-content">
        <div
          v-if="message.content"
          class="md-body"
          @click="onMarkdownClick"
        >
          <div v-html="renderedHtml"></div>
          <span v-if="isStreaming" class="stream-caret" aria-hidden="true"></span>
        </div>

        <div v-else-if="isStreaming" class="pending-state">
          <span class="pending-dot"></span>
          <span>{{ pendingLabel }}</span>
        </div>

        <div v-if="message.stopped && !isStreaming" class="stopped-note">已停止生成</div>
      </div>

      <!-- Source citations -->
      <section v-if="message.references?.length" class="refs-panel">
        <button
          type="button"
          class="refs-toggle"
          :aria-expanded="refsOpen"
          @click="refsOpen = !refsOpen"
        >
          <AppIcon :name="refsOpen ? 'chevron-down' : 'chevron-right'" :size="14" />
          <AppIcon name="book-open" :size="14" class="refs-lead-icon" />
          <span class="refs-title">参考来源</span>
          <span class="refs-count tnum">{{ message.references.length }} 段</span>
          <span v-if="!refsOpen && refFilesSummary" class="refs-files-preview">
            {{ refFilesSummary }}
          </span>
        </button>

        <div v-if="refsOpen" class="refs-list">
          <div v-for="(item, idx) in message.references" :key="idx" class="ref-card">
            <div class="ref-head">
              <span class="ref-index tnum">{{ String(idx + 1).padStart(2, '0') }}</span>
              <span class="ref-filename" :title="item.meta?.filename || '未命名文档'">
                {{ item.meta?.filename || '未命名文档' }}
              </span>
              <span v-if="item.meta?.chunk !== undefined" class="ref-loc tnum">
                第 {{ item.meta.chunk + 1 }}<template v-if="item.meta.total"> / {{ item.meta.total }}</template> 段
              </span>

              <div class="ref-right">
                <span class="score-wrap" :title="`相关性得分 ${item.score.toFixed(3)}`">
                  <span class="score-bar">
                    <span class="score-fill" :style="{ width: `${scorePercent(item.score)}%` }"></span>
                  </span>
                  <span class="score-num tnum">{{ item.score.toFixed(2) }}</span>
                </span>

                <button
                  type="button"
                  class="ref-copy-btn"
                  @click="copyRef(item.text, idx)"
                >
                  <AppIcon :name="copiedRefIdx === idx ? 'check' : 'copy'" :size="12" />
                  <span>{{ copiedRefIdx === idx ? '已复制' : '复制' }}</span>
                </button>
              </div>
            </div>

            <p class="ref-text" :class="{ 'is-expanded': expandedRefs.has(idx) }">
              {{ item.text }}
            </p>

            <button
              v-if="item.text.length > 160"
              type="button"
              class="ref-expand-btn"
              @click="toggleRefExpand(idx)"
            >
              {{ expandedRefs.has(idx) ? '收起原文' : '展开原文' }}
            </button>
          </div>
        </div>
      </section>

      <!-- Action bar below completed assistant message -->
      <div v-if="!isStreaming && !message.isError && message.content" class="row-actions" :class="{ 'is-visible': isLatest }">
        <button type="button" class="action-btn" @click="copyMessage">
          <AppIcon :name="copied ? 'check' : 'copy'" :size="13" />
          <span>{{ copied ? '已复制' : '复制回答' }}</span>
        </button>

        <button
          v-if="canRegenerate && !disabled"
          type="button"
          class="action-btn"
          @click="emit('regenerate')"
        >
          <AppIcon name="refresh" :size="13" />
          <span>重新生成</span>
        </button>

        <button
          v-if="message.references?.length"
          type="button"
          class="action-btn"
          @click="refsOpen = !refsOpen"
        >
          <AppIcon name="book-open" :size="13" />
          <span>{{ refsOpen ? '收起引用' : `查看引用 (${message.references.length})` }}</span>
        </button>
      </div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import type { ChatMessage, ToolStep } from '@/types/chat'
import { copyToClipboard, renderMarkdown } from '@/utils/markdown'
import { formatMs, formatToolArgs, getToolLabel, isDangerousTool } from '@/utils/tools'

const props = defineProps<{
  message: ChatMessage
  isStreaming: boolean
  isLatest: boolean
  confirmingId: string
  canRegenerate: boolean
  disabled: boolean
}>()

const emit = defineEmits<{
  confirm: [step: ToolStep, approved: boolean]
  regenerate: []
  editPrompt: [text: string]
}>()

const copied = ref(false)
const copiedRefIdx = ref<number | null>(null)
const userToggledTrace = ref(false)
const traceOpen = ref(props.isStreaming)
const refsOpen = ref(false)
const expandedRefs = reactive(new Set<number>())

const renderedHtml = computed(() => renderMarkdown(props.message.content))

const waitingSteps = computed(() =>
  (props.message.steps ?? []).filter((s) => s.status === 'waiting'),
)

// Filter out legacy "[调用工具]" lines from older saved localStorage messages
const cleanThinking = computed(() => {
  const raw = props.message.thinking?.trim()
  if (!raw) return ''
  const filtered = raw
    .split('\n')
    .filter((line) => !line.startsWith('[调用工具] '))
    .join('\n')
    .trim()
  return filtered
})

const hasTrace = computed(
  () => Boolean(props.message.steps?.length || cleanThinking.value),
)

const cleanErrorText = computed(() =>
  props.message.content.replace(/^❌\s*/, '').trim() || '请求失败，请稍后重试',
)

const pendingLabel = computed(() => {
  const steps = props.message.steps ?? []
  if (steps.some((s) => s.status === 'waiting')) return '等待确认工具操作…'
  const active = steps.find((s) => s.status === 'running')
  if (active) return `正在执行 ${getToolLabel(active.name)}…`
  return '正在思考与检索…'
})

const traceSummary = computed(() => {
  const steps = props.message.steps ?? []
  if (!steps.length) return '模型推理'
  const running = steps.filter((s) => s.status === 'running').length
  const waiting = steps.filter((s) => s.status === 'waiting').length
  const failed = steps.filter((s) => s.status === 'failed').length
  const totalMs = steps.reduce((acc, s) => acc + (s.ms ?? 0), 0)

  if (waiting > 0) return `${steps.length} 个工具 · 等待确认`
  if (running > 0) return `${steps.length} 个工具 · 执行中`
  if (failed > 0) return `${steps.length} 个工具 · ${failed} 项失败`
  return totalMs > 0 ? `${steps.length} 个工具 · ${formatMs(totalMs)}` : `${steps.length} 个工具`
})

const refFilesSummary = computed(() => {
  const names = new Set<string>()
  for (const r of props.message.references ?? []) {
    if (r.meta?.filename) names.add(r.meta.filename)
  }
  const arr = [...names]
  if (!arr.length) return ''
  if (arr.length <= 2) return arr.join('、')
  return `${arr.slice(0, 2).join('、')} 等 ${arr.length} 份文档`
})

// Auto-expand trace while streaming unless the user manually collapsed it
watch(
  () => [props.isStreaming, props.message.steps?.length ?? 0] as const,
  ([streaming, count]) => {
    if (streaming && count > 0 && !userToggledTrace.value) {
      traceOpen.value = true
    }
  },
)

function toggleTrace() {
  userToggledTrace.value = true
  traceOpen.value = !traceOpen.value
}

function stepStatusText(step: ToolStep): string {
  switch (step.status) {
    case 'running':
      return '调用中…'
    case 'waiting':
      return '待确认'
    case 'done':
      return step.ms !== undefined ? `完成 ${formatMs(step.ms)}` : '完成'
    case 'cancelled':
      return '已取消'
    case 'failed':
      return step.ms !== undefined ? `失败 ${formatMs(step.ms)}` : '失败'
  }
}

function formatArgValue(val: unknown): string {
  if (typeof val === 'string') return val
  return JSON.stringify(val)
}

function scorePercent(score: number): number {
  const clamped = Math.max(0, Math.min(1, Number.isFinite(score) ? score : 0))
  return Math.round(clamped * 100)
}

function toggleRefExpand(idx: number) {
  if (expandedRefs.has(idx)) expandedRefs.delete(idx)
  else expandedRefs.add(idx)
}

async function copyMessage() {
  const ok = await copyToClipboard(props.message.content)
  if (!ok) return
  copied.value = true
  window.setTimeout(() => {
    copied.value = false
  }, 1600)
}

async function copyRef(text: string, idx: number) {
  const ok = await copyToClipboard(text)
  if (!ok) return
  copiedRefIdx.value = idx
  window.setTimeout(() => {
    if (copiedRefIdx.value === idx) copiedRefIdx.value = null
  }, 1600)
}

async function onMarkdownClick(e: MouseEvent) {
  const target = e.target as HTMLElement | null
  const btn = target?.closest<HTMLButtonElement>('[data-copy-code]')
  if (!btn) return
  const code = btn.closest('.code-block')?.querySelector('code')?.textContent ?? ''
  if (!code) return
  const ok = await copyToClipboard(code)
  if (!ok) return
  const prev = btn.textContent
  btn.textContent = '已复制'
  btn.classList.add('is-copied')
  window.setTimeout(() => {
    btn.textContent = prev || '复制代码'
    btn.classList.remove('is-copied')
  }, 1600)
}
</script>

<style scoped lang="scss">
.msg-row {
  width: 100%;
  max-width: 820px;
  margin: 0 auto;
  display: flex;
  animation: msgEnter var(--dur-slow) var(--ease) both;

  &.is-user {
    justify-content: flex-end;
  }

  &.is-ai {
    align-items: flex-start;
    gap: 12px;
  }
}

@keyframes msgEnter {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

/* ---------- User message ---------- */
.user-col {
  max-width: min(78%, 620px);
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}

.user-bubble {
  padding: 10px 16px;
  border-radius: var(--radius-lg);
  border-bottom-right-radius: var(--radius-xs);
  background: var(--surface-raised);
  border: 1px solid var(--border-strong);
  color: var(--text-primary);
  font-size: 14px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

/* ---------- Assistant message ---------- */
.ai-mark {
  width: 28px;
  height: 28px;
  margin-top: 2px;
  flex-shrink: 0;
  border-radius: var(--radius-md);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--accent);
  display: flex;
  align-items: center;
  justify-content: center;
}

.ai-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ---------- Dangerous tool confirmation banner ---------- */
.confirm-banner {
  padding: 16px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--accent-border);
  border-left: 3px solid var(--accent);
  display: flex;
  flex-direction: column;
  gap: 12px;

  &.is-danger {
    border-color: var(--danger-border);
    border-left-color: var(--danger);
    background: rgba(229, 100, 88, 0.05);

    .confirm-icon {
      color: var(--danger);
    }
  }
}

.confirm-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.confirm-icon {
  color: var(--accent);
  flex-shrink: 0;
}

.confirm-title-wrap {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.confirm-title {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-primary);
}

.confirm-fn {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.confirm-args {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.confirm-arg-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 12px;
}

.confirm-arg-key {
  color: var(--text-muted);
  flex-shrink: 0;
}

.confirm-arg-val {
  color: var(--text-primary);
  word-break: break-all;
}

.confirm-desc {
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-secondary);
}

.confirm-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.confirm-action-btn {
  height: 32px;
  padding: 0 14px;
}

/* ---------- Execution trace ---------- */
.trace-panel {
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}

.trace-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 12px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
  text-align: left;
  transition: background-color var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface-raised);
    color: var(--text-primary);
  }
}

.trace-lead-icon {
  color: var(--text-muted);
}

.trace-label {
  font-weight: 500;
  color: var(--text-primary);
}

.trace-summary {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.trace-body {
  border-top: 1px solid var(--border);
  padding: 10px 12px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tool-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tool-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 26px;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  background: var(--bg);
  border: 1px solid var(--border);
  font-size: 12px;
  min-width: 0;
}

.tool-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--text-muted);
}

.tool-row.is-running .tool-dot,
.tool-row.is-waiting .tool-dot {
  background: var(--accent);
  animation: activePulse 1.2s ease-in-out infinite;
}

.tool-row.is-done .tool-dot {
  background: var(--ok);
}

.tool-row.is-failed .tool-dot {
  background: var(--danger);
}

@keyframes activePulse {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

.tool-title {
  color: var(--text-primary);
  font-weight: 500;
  flex-shrink: 0;
}

.tool-fn {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.tool-args {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-secondary);
}

.tool-status {
  margin-left: auto;
  flex-shrink: 0;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.tool-row.is-done .tool-status {
  color: var(--ok);
}

.tool-row.is-failed .tool-status {
  color: var(--danger);
}

.tool-row.is-waiting .tool-status {
  color: var(--accent-text);
}

.thinking-block {
  padding-top: 8px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.thinking-heading {
  font-size: 12px;
  color: var(--text-muted);
}

.thinking-text {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

/* ---------- Error state ---------- */
.error-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-radius: var(--radius-lg);
  background: var(--danger-subtle);
  border: 1px solid var(--danger-border);
  color: var(--danger);
}

.error-body {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}

.error-icon {
  margin-top: 2px;
  flex-shrink: 0;
}

.error-text {
  font-size: 13px;
  line-height: 1.6;
  word-break: break-word;
}

.error-retry-btn {
  flex-shrink: 0;
  height: 28px;
  padding: 0 10px;
  font-size: 12px;
}

/* ---------- Assistant prose ---------- */
.ai-content {
  padding-top: 2px;
}

.pending-state {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
  font-size: 13px;
  color: var(--text-muted);
}

.pending-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: activePulse 1.2s ease-in-out infinite;
}

.stopped-note {
  margin-top: 8px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.stream-caret {
  display: inline-block;
  width: 6px;
  height: 15px;
  margin-left: 3px;
  border-radius: 1px;
  background: var(--accent);
  vertical-align: -2px;
  animation: caretBlink 0.9s steps(2) infinite;
}

@keyframes caretBlink {
  0%,
  50% {
    opacity: 1;
  }
  51%,
  100% {
    opacity: 0;
  }
}

/* ---------- Source citations ---------- */
.refs-panel {
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}

.refs-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 12px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
  text-align: left;
  transition: background-color var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface-raised);
    color: var(--text-primary);
  }
}

.refs-lead-icon {
  color: var(--accent);
}

.refs-title {
  font-weight: 500;
  color: var(--text-primary);
  flex-shrink: 0;
}

.refs-count {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--accent-text);
  flex-shrink: 0;
}

.refs-files-preview {
  margin-left: auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--text-muted);
}

.refs-list {
  border-top: 1px solid var(--border);
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ref-card {
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ref-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ref-index {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent-text);
  flex-shrink: 0;
}

.ref-filename {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-primary);
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 280px;
}

.ref-loc {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.ref-right {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.score-wrap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.score-bar {
  width: 36px;
  height: 4px;
  border-radius: 2px;
  background: var(--surface-raised);
  overflow: hidden;
}

.score-fill {
  display: block;
  height: 100%;
  background: var(--accent);
  border-radius: 2px;
}

.score-num {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.ref-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-xs);
  background: var(--surface);
  color: var(--text-muted);
  font-family: inherit;
  font-size: 11px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);

  &:hover {
    color: var(--text-primary);
    border-color: var(--border-strong);
  }
}

.ref-text {
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;

  &.is-expanded {
    display: block;
    -webkit-line-clamp: unset;
  }
}

.ref-expand-btn {
  align-self: flex-start;
  border: none;
  background: transparent;
  color: var(--accent-text);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  padding: 0;

  &:hover {
    text-decoration: underline;
    text-underline-offset: 3px;
  }
}

/* ---------- Hover actions ---------- */
.row-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  opacity: 0;
  transition: opacity var(--dur-fast) var(--ease);

  &.is-right {
    justify-content: flex-end;
  }

  &.is-visible {
    opacity: 1;
  }
}

.msg-row:hover .row-actions,
.msg-row:focus-within .row-actions {
  opacity: 1;
}

.action-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 8px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease),
    border-color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface);
    border-color: var(--border);
    color: var(--text-primary);
  }
}

/* ---------- Markdown typography ---------- */
.md-body {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text-primary);
  word-break: break-word;

  :deep(> div > :first-child) {
    margin-top: 0;
  }

  :deep(> div > :last-child) {
    margin-bottom: 0;
  }

  :deep(p) {
    margin: 0 0 12px;
  }

  :deep(h1),
  :deep(h2),
  :deep(h3),
  :deep(h4) {
    margin: 20px 0 10px;
    font-weight: 500;
    line-height: 1.35;
    color: var(--text-primary);
  }

  :deep(h1) {
    font-size: 19px;
  }

  :deep(h2) {
    font-size: 16px;
  }

  :deep(h3) {
    font-size: 15px;
  }

  :deep(ul),
  :deep(ol) {
    margin: 0 0 12px;
    padding-left: 20px;
  }

  :deep(li) {
    margin: 4px 0;
  }

  :deep(strong) {
    font-weight: 600;
    color: var(--text-primary);
  }

  :deep(code:not(.hljs)) {
    padding: 1px 6px;
    border: 1px solid var(--border);
    border-radius: var(--radius-xs);
    background: var(--surface-raised);
    color: var(--accent-text);
    font-family: var(--font-mono);
    font-size: 12.5px;
  }

  :deep(.code-block) {
    margin: 12px 0;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    background: var(--bg-deep);
    overflow: hidden;
  }

  :deep(.code-head) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 32px;
    padding: 0 12px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
  }

  :deep(.code-lang) {
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--text-muted);
  }

  :deep(.code-copy) {
    height: 22px;
    padding: 0 8px;
    border: 1px solid var(--border);
    border-radius: var(--radius-xs);
    background: transparent;
    color: var(--text-secondary);
    font-family: inherit;
    font-size: 11px;
    cursor: pointer;
    transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

    &:hover {
      background: var(--surface-raised);
      color: var(--text-primary);
    }

    &.is-copied {
      color: var(--ok);
      border-color: var(--ok-border);
    }
  }

  :deep(pre) {
    margin: 0;
    padding: 12px 14px;
    overflow-x: auto;
    background: transparent;

    code {
      padding: 0;
      border: none;
      background: transparent;
      font-family: var(--font-mono);
      font-size: 12.5px;
      line-height: 1.65;
    }
  }

  :deep(blockquote) {
    margin: 12px 0;
    padding: 4px 0 4px 14px;
    border-left: 2px solid var(--accent-border);
    color: var(--text-secondary);
  }

  :deep(.table-wrap) {
    margin: 12px 0;
    overflow-x: auto;
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
  }

  :deep(table) {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  :deep(th),
  :deep(td) {
    padding: 8px 12px;
    border-bottom: 1px solid var(--border);
    border-right: 1px solid var(--border);
    text-align: left;

    &:last-child {
      border-right: none;
    }
  }

  :deep(tr:last-child td) {
    border-bottom: none;
  }

  :deep(th) {
    background: var(--surface);
    font-weight: 500;
    color: var(--text-primary);
  }

  :deep(a) {
    color: var(--accent-text);
    text-decoration: none;
    border-bottom: 1px solid var(--accent-border);

    &:hover {
      border-bottom-color: var(--accent-text);
    }
  }

  :deep(hr) {
    margin: 16px 0;
    border: none;
    border-top: 1px solid var(--border);
  }
}

@media (max-width: 720px) {
  .user-col {
    max-width: 90%;
  }

  .ai-mark {
    display: none;
  }

  .row-actions {
    opacity: 1;
  }

  .tool-fn {
    display: none;
  }
}
</style>
