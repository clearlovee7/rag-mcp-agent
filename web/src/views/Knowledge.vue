<template>
  <div
    class="knowledge-view"
    @dragenter.prevent="onPageDragEnter"
    @dragover.prevent
    @dragleave.prevent="onPageDragLeave"
    @drop.prevent="onPageDrop"
  >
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
        <h1 class="top-title">知识库</h1>
        <span class="top-sep" aria-hidden="true"></span>
        <span class="top-meta">{{ fileCount }} 份文档 · {{ storeTotal }} 段片段</span>
      </div>

      <div class="top-actions">
        <button
          type="button"
          class="btn btn-ghost"
          :disabled="storeLoading"
          @click="refreshStore(true)"
        >
          <AppIcon name="refresh" :size="15" :class="{ 'is-spinning': storeLoading }" />
          <span class="hide-xs">刷新</span>
        </button>

        <button
          type="button"
          class="btn btn-primary"
          @click="openDrawer('file')"
        >
          <AppIcon name="plus" :size="15" />
          <span>导入文档</span>
        </button>
      </div>
    </header>

    <main class="kb-scroll scroll-area">
      <div class="kb-container">
        <!-- Compact corpus stats strip -->
        <section class="stats-strip" aria-label="知识库概览">
          <div class="stat-cell">
            <span class="stat-label">总片段数</span>
            <span class="stat-value tnum">{{ storeTotal.toLocaleString() }}</span>
          </div>
          <div class="stat-cell">
            <span class="stat-label">已入库文档</span>
            <span class="stat-value tnum">{{ fileCount.toLocaleString() }}</span>
          </div>
          <div class="stat-cell">
            <span class="stat-label">平均片段 / 文档</span>
            <span class="stat-value tnum">{{ avgChunksPerDoc }}</span>
          </div>
        </section>

        <!-- Background upload banner when drawer is closed while processing -->
        <div
          v-if="uploading && !drawerOpen"
          class="bg-upload-bar"
          role="status"
          aria-live="polite"
        >
          <span class="bg-dot"></span>
          <span class="bg-text">
            正在处理导入任务
            <template v-if="batchTotal > 1">（第 {{ batchIndex }} / {{ batchTotal }} 份）</template>
            · {{ PIPELINE_STAGES[activeStageIdx] || '处理' }}中 · 已用 {{ uploadSeconds }}s
          </span>
          <button type="button" class="btn btn-secondary bg-view-btn" @click="drawerOpen = true">
            查看进度
          </button>
        </div>

        <!-- Inline feedback banner if user closed drawer right after finish -->
        <div
          v-if="resultBanner && !drawerOpen"
          class="result-banner"
          :class="resultBanner.ok ? 'is-ok' : 'is-error'"
          role="status"
        >
          <AppIcon :name="resultBanner.ok ? 'check' : 'alert-circle'" :size="15" />
          <span class="result-text">{{ resultBanner.text }}</span>
          <button
            type="button"
            class="result-close"
            aria-label="关闭提示"
            @click="resultBanner = null"
          >
            <AppIcon name="x" :size="13" />
          </button>
        </div>

        <!-- Full-width scalable corpus browser -->
        <section class="corpus-shell" aria-label="文档列表">
          <div class="toolbar">
            <div class="toolbar-left">
              <div class="search-box">
                <AppIcon name="search" :size="14" class="search-icon" />
                <input
                  v-model="searchQuery"
                  type="text"
                  class="search-input"
                  placeholder="搜索文档名…"
                />
                <button
                  v-if="searchQuery"
                  type="button"
                  class="search-clear"
                  aria-label="清空搜索"
                  @click="searchQuery = ''"
                >
                  <AppIcon name="x" :size="13" />
                </button>
              </div>

              <!-- Extension filter tabs (shown when >= 2 file types exist) -->
              <div v-if="extCounts.length > 1" class="ext-filters" role="group" aria-label="按格式筛选">
                <button
                  type="button"
                  class="ext-pill"
                  :class="{ 'is-active': selectedExt === 'ALL' }"
                  @click="selectedExt = 'ALL'"
                >
                  全部 <span class="pill-count tnum">{{ fileCount }}</span>
                </button>
                <button
                  v-for="[ext, cnt] in extCounts"
                  :key="ext"
                  type="button"
                  class="ext-pill"
                  :class="{ 'is-active': selectedExt === ext }"
                  @click="selectedExt = ext"
                >
                  {{ ext }} <span class="pill-count tnum">{{ cnt }}</span>
                </button>
              </div>
            </div>

            <div class="toolbar-right">
              <span class="toolbar-meta tnum">
                <template v-if="isFiltering">匹配 {{ filteredFiles.length }} / {{ fileCount }} 份</template>
                <template v-else>共 {{ fileCount }} 份文档</template>
              </span>

              <button
                type="button"
                class="sort-btn"
                :title="sortBy === 'chunks' ? '当前按片段数降序，点击切换按名称' : '当前按名称排序，点击切换按片段数'"
                @click="toggleSort"
              >
                {{ sortBy === 'chunks' ? '按段数排序' : '按名称排序' }}
              </button>
            </div>
          </div>

          <!-- Error state -->
          <div v-if="storeError" class="table-state">
            <div class="store-error-box" role="alert">
              <AppIcon name="alert-circle" :size="15" />
              <span>库状态读取失败：{{ storeError }}</span>
              <button type="button" class="btn btn-secondary retry-sm" @click="refreshStore(true)">
                重试
              </button>
            </div>
          </div>

          <!-- Empty corpus state -->
          <div v-else-if="fileEntries.length === 0 && storeLoaded" class="empty-corpus">
            <div class="empty-icon-box">
              <AppIcon name="upload" :size="20" />
            </div>
            <p class="empty-corpus-title">知识库暂未导入文档</p>
            <p class="empty-corpus-desc">
              支持拖入 .md / .txt / .pdf / .docx 文件，或直接粘贴文本切分入库
            </p>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary" @click="openDrawer('file')">
                <AppIcon name="upload" :size="14" />
                <span>上传文档</span>
              </button>
              <button type="button" class="btn btn-secondary" @click="openDrawer('text')">
                <AppIcon name="text" :size="14" />
                <span>粘贴文本</span>
              </button>
            </div>
          </div>

          <!-- Empty filter result state -->
          <div v-else-if="filteredFiles.length === 0" class="empty-corpus">
            <p class="empty-corpus-title">没有符合条件的文档</p>
            <p class="empty-corpus-desc">
              当前筛选条件下未找到匹配项
            </p>
            <button type="button" class="btn btn-secondary" @click="resetFilters">
              重置筛选
            </button>
          </div>

          <!-- Scalable dense table -->
          <template v-else>
            <div class="doc-table" role="table" aria-label="已入库文档列表">
              <div class="doc-thead" role="row">
                <span class="col-idx" role="columnheader">#</span>
                <span class="col-name" role="columnheader">文档名称</span>
                <span class="col-ext" role="columnheader">格式</span>
                <span class="col-chunks" role="columnheader">片段数</span>
                <span class="col-share" role="columnheader">库占比</span>
                <span class="col-action" role="columnheader">操作</span>
              </div>

              <div class="doc-tbody" role="rowgroup">
                <div
                  v-for="([name, count], idx) in pagedFiles"
                  :key="name"
                  class="doc-tr"
                  role="row"
                >
                  <span class="col-idx tnum" role="cell">
                    {{ String((currentPage - 1) * pageSize + idx + 1).padStart(2, '0') }}
                  </span>

                  <div class="col-name" role="cell">
                    <span class="mobile-ext">{{ getFileExt(name) }}</span>
                    <span class="doc-name-text" :title="name">{{ name }}</span>
                  </div>

                  <span class="col-ext" role="cell">
                    <span class="file-ext">{{ getFileExt(name) }}</span>
                  </span>

                  <span class="col-chunks tnum" role="cell">{{ count.toLocaleString() }} 段</span>

                  <div class="col-share" role="cell">
                    <div class="share-track" aria-hidden="true">
                      <div class="share-fill" :style="{ width: `${sharePercent(count)}%` }"></div>
                    </div>
                    <span class="share-text tnum">{{ formatShare(count) }}</span>
                  </div>

                  <div class="col-action" role="cell">
                    <button
                      type="button"
                      class="doc-ask-btn"
                      title="在对话页围绕该文档提问"
                      @click="askAboutDoc(name)"
                    >
                      <span>提问</span>
                      <AppIcon name="arrow-up-right" :size="13" />
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- Footer: Pagination when corpus is large, quiet drag hint when small -->
            <div class="table-footer">
              <span v-if="totalPages <= 1" class="footer-hint">
                可将 .md / .txt / .pdf / .docx 直接拖入页面任意位置快速导入
              </span>

              <template v-else>
                <span class="footer-range tnum">
                  第 {{ pageRangeStart }}–{{ pageRangeEnd }} 项，共 {{ filteredFiles.length }} 份
                </span>

                <div class="pager">
                  <select
                    v-model.number="pageSize"
                    class="page-size-select tnum"
                    aria-label="每页显示条数"
                  >
                    <option :value="15">15 / 页</option>
                    <option :value="30">30 / 页</option>
                    <option :value="50">50 / 页</option>
                  </select>

                  <button
                    type="button"
                    class="pager-btn"
                    :disabled="currentPage <= 1"
                    @click="currentPage -= 1"
                  >
                    上一页
                  </button>
                  <span class="pager-page tnum">{{ currentPage }} / {{ totalPages }}</span>
                  <button
                    type="button"
                    class="pager-btn"
                    :disabled="currentPage >= totalPages"
                    @click="currentPage += 1"
                  >
                    下一页
                  </button>
                </div>
              </template>
            </div>
          </template>
        </section>
      </div>
    </main>

    <!-- Full-page drag-anywhere drop overlay -->
    <div v-if="pageDragDepth > 0 && !drawerOpen" class="page-drop-overlay" aria-hidden="true">
      <div class="page-drop-card">
        <AppIcon name="upload" :size="24" class="page-drop-icon" />
        <p class="page-drop-title">释放文件以添加到导入队列</p>
        <p class="page-drop-sub">支持 .md / .txt / .pdf / .docx · 单文件不超过 10 MB</p>
      </div>
    </div>

    <!-- Slide-over Import Workbench Drawer -->
    <div
      v-if="drawerOpen"
      class="drawer-backdrop"
      aria-hidden="true"
      @click="closeDrawer"
    ></div>

    <aside
      class="import-drawer"
      :class="{ 'is-open': drawerOpen }"
      role="dialog"
      aria-modal="true"
      aria-label="导入内容到知识库"
    >
      <div class="drawer-head">
        <div class="drawer-title-group">
          <h2 class="drawer-title">导入内容</h2>
          <span class="drawer-sub">解析 → 切分 → 向量化 → 写入</span>
        </div>
        <button
          type="button"
          class="drawer-close-btn"
          aria-label="关闭导入面板"
          @click="closeDrawer"
        >
          <AppIcon name="x" :size="16" />
        </button>
      </div>

      <div class="drawer-body scroll-area">
        <div class="seg-tabs" role="tablist" aria-label="导入方式">
          <button
            type="button"
            role="tab"
            class="seg-tab"
            :class="{ 'is-active': ingestTab === 'file' }"
            :aria-selected="ingestTab === 'file'"
            :disabled="uploading"
            @click="ingestTab = 'file'"
          >
            <AppIcon name="upload" :size="14" />
            <span>上传文件</span>
          </button>
          <button
            type="button"
            role="tab"
            class="seg-tab"
            :class="{ 'is-active': ingestTab === 'text' }"
            :aria-selected="ingestTab === 'text'"
            :disabled="uploading"
            @click="ingestTab = 'text'"
          >
            <AppIcon name="text" :size="14" />
            <span>粘贴文本</span>
          </button>
        </div>

        <!-- File upload pane -->
        <div v-if="ingestTab === 'file'" class="ingest-pane">
          <div
            class="drop-zone"
            :class="{ 'is-dragging': dropDragDepth > 0, 'is-disabled': uploading }"
            role="button"
            tabindex="0"
            @click="pickFile"
            @keydown.enter.prevent="pickFile"
            @keydown.space.prevent="pickFile"
            @dragenter.prevent.stop="onDropZoneEnter"
            @dragover.prevent.stop
            @dragleave.prevent.stop="onDropZoneLeave"
            @drop.prevent.stop="onDropZoneDrop"
          >
            <input
              ref="fileInput"
              type="file"
              accept=".md,.txt,.text,.pdf,.docx"
              multiple
              hidden
              @change="onFileChange"
            />

            <AppIcon name="upload" :size="20" class="drop-icon" />
            <p class="drop-title">拖拽文件到这里，或点击选择</p>
            <p class="drop-tip">支持 .md / .txt / .pdf / .docx · 支持多选 · ≤ 10 MB</p>
          </div>

          <ul v-if="queue.length > 0" class="queue-list">
            <li
              v-for="item in queue"
              :key="item.id"
              class="queue-item"
              :class="`is-${item.status}`"
            >
              <span class="file-ext">{{ getFileExt(item.file.name) }}</span>
              <div class="queue-meta">
                <span class="queue-name" :title="item.file.name">{{ item.file.name }}</span>
                <span class="queue-sub tnum">
                  {{ formatBytes(item.file.size) }}
                  <template v-if="item.message"> · {{ item.message }}</template>
                </span>
              </div>
              <button
                v-if="!uploading"
                type="button"
                class="queue-remove"
                aria-label="移除文件"
                @click="removeQueuedFile(item.id)"
              >
                <AppIcon name="x" :size="14" />
              </button>
            </li>
          </ul>
        </div>

        <!-- Direct text paste pane (/api/ingest) -->
        <div v-else class="ingest-pane">
          <label class="field">
            <span class="field-label">文档名称</span>
            <input
              v-model="pasteFilename"
              type="text"
              class="text-input"
              placeholder="例如：产品架构说明.md"
              :disabled="uploading"
            />
          </label>

          <label class="field">
            <div class="field-label-row">
              <span class="field-label">文本内容</span>
              <span class="field-meta tnum">{{ pasteContent.length.toLocaleString() }} 字</span>
            </div>
            <textarea
              v-model="pasteContent"
              rows="8"
              class="text-area scroll-area"
              placeholder="粘贴需要入库的纯文本或 Markdown 内容…"
              :disabled="uploading"
            ></textarea>
          </label>
        </div>

        <!-- Ingest mode selector -->
        <div class="mode-section">
          <span class="section-label">写入模式</span>
          <div class="mode-grid" role="radiogroup" aria-label="写入模式">
            <button
              type="button"
              role="radio"
              class="mode-option"
              :class="{ 'is-active': mode === 'append' }"
              :aria-checked="mode === 'append'"
              :disabled="uploading"
              @click="mode = 'append'"
            >
              <span class="radio-dot"></span>
              <div class="mode-copy">
                <span class="mode-name">追加 / 更新</span>
                <span class="mode-desc">同名文档替换旧片段，保留其他内容</span>
              </div>
            </button>

            <button
              type="button"
              role="radio"
              class="mode-option is-destructive"
              :class="{ 'is-active': mode === 'replace' }"
              :aria-checked="mode === 'replace'"
              :disabled="uploading"
              @click="mode = 'replace'"
            >
              <span class="radio-dot"></span>
              <div class="mode-copy">
                <span class="mode-name">清空重建</span>
                <span class="mode-desc">移除当前全部文档后重新写入</span>
              </div>
            </button>
          </div>

          <p v-if="mode === 'replace' && storeTotal > 0" class="replace-caution">
            <AppIcon name="shield-alert" :size="14" />
            <span>提交前会二次确认，现有 {{ fileCount }} 份文档（{{ storeTotal }} 段）将被清空</span>
          </p>
        </div>

        <!-- Inline pipeline progress -->
        <div v-if="uploading" class="pipeline-box" role="status" aria-live="polite">
          <div class="pipeline-head">
            <span class="pipeline-label">处理流水线</span>
            <span class="pipeline-time tnum">已用 {{ uploadSeconds }}s</span>
          </div>
          <ol class="pipeline-steps">
            <li
              v-for="(stage, idx) in PIPELINE_STAGES"
              :key="stage"
              class="pipeline-step"
              :class="{
                'is-done': idx < activeStageIdx,
                'is-active': idx === activeStageIdx,
              }"
            >
              <span class="stage-idx tnum">0{{ idx + 1 }}</span>
              <span class="stage-name">{{ stage }}</span>
            </li>
          </ol>
        </div>

        <!-- Result banner -->
        <div
          v-if="resultBanner"
          class="result-banner"
          :class="resultBanner.ok ? 'is-ok' : 'is-error'"
          role="status"
        >
          <AppIcon :name="resultBanner.ok ? 'check' : 'alert-circle'" :size="15" />
          <span class="result-text">{{ resultBanner.text }}</span>
          <button
            type="button"
            class="result-close"
            aria-label="关闭提示"
            @click="resultBanner = null"
          >
            <AppIcon name="x" :size="13" />
          </button>
        </div>
      </div>

      <div class="drawer-foot">
        <button
          type="button"
          class="btn btn-secondary"
          @click="closeDrawer"
        >
          {{ uploading ? '后台运行' : '取消' }}
        </button>

        <button
          type="button"
          class="btn drawer-submit-btn"
          :class="mode === 'replace' ? 'btn-danger-outline' : 'btn-primary'"
          :disabled="!canSubmit || uploading"
          @click="handleSubmit"
        >
          <template v-if="uploading">
            处理中
            <template v-if="batchTotal > 1">（{{ batchIndex }} / {{ batchTotal }}）</template>
            · {{ uploadSeconds }}s
          </template>
          <template v-else-if="ingestTab === 'file'">
            {{ queue.length > 1 ? `批量入库（${queue.length} 份）` : '开始入库' }}
          </template>
          <template v-else>写入知识库</template>
        </button>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import AppIcon from '@/components/AppIcon.vue'
import { useLayout } from '@/composables/useLayout'
import { useStoreInfo } from '@/composables/useStoreInfo'
import type { ApiError, IngestMode, IngestResult } from '@/types/knowledge'
import { getFileExt } from '@/utils/tools'

interface QueuedFile {
  id: string
  file: File
  status: 'ready' | 'uploading' | 'done' | 'error'
  message?: string
}

const ALLOWED_EXTS = new Set(['.md', '.txt', '.text', '.pdf', '.docx'])
const MAX_BYTES = 10 * 1024 * 1024
const PIPELINE_STAGES = ['解析', '切分', '向量化', '写入']

const router = useRouter()
const { openMobileNav } = useLayout()
const {
  storeTotal,
  storeLoading,
  storeError,
  storeLoaded,
  fileEntries,
  fileCount,
  fetchStoreInfo,
} = useStoreInfo()

// Drawer & ingest workbench state
const drawerOpen = ref(false)
const ingestTab = ref<'file' | 'text'>('file')
const mode = ref<IngestMode>('append')
const fileInput = ref<HTMLInputElement | null>(null)
const queue = ref<QueuedFile[]>([])
const dropDragDepth = ref(0)
const pageDragDepth = ref(0)

const pasteFilename = ref('')
const pasteContent = ref('')

const uploading = ref(false)
const uploadSeconds = ref(0)
const batchIndex = ref(0)
const batchTotal = ref(0)
const resultBanner = ref<{ ok: boolean; text: string } | null>(null)

// Corpus table filter / sort / pagination state
const searchQuery = ref('')
const selectedExt = ref<string>('ALL')
const sortBy = ref<'chunks' | 'name'>('chunks')
const currentPage = ref(1)
const pageSize = ref(15)

let timer: number | undefined

const avgChunksPerDoc = computed(() => {
  if (fileCount.value === 0) return '0'
  const avg = storeTotal.value / fileCount.value
  return Number.isInteger(avg) ? String(avg) : avg.toFixed(1)
})

const activeStageIdx = computed(() => {
  if (!uploading.value) return -1
  if (uploadSeconds.value < 1) return 0
  if (uploadSeconds.value < 2) return 1
  if (uploadSeconds.value < 6) return 2
  return 3
})

const canSubmit = computed(() => {
  if (ingestTab.value === 'file') return queue.value.length > 0
  return pasteContent.value.trim().length > 0
})

const extCounts = computed(() => {
  const counts = new Map<string, number>()
  for (const [name] of fileEntries.value) {
    const ext = getFileExt(name)
    counts.set(ext, (counts.get(ext) ?? 0) + 1)
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1])
})

const isFiltering = computed(
  () => searchQuery.value.trim().length > 0 || selectedExt.value !== 'ALL',
)

const filteredFiles = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  const extFilter = selectedExt.value

  const list = fileEntries.value.filter(([name]) => {
    if (extFilter !== 'ALL' && getFileExt(name) !== extFilter) return false
    if (q && !name.toLowerCase().includes(q)) return false
    return true
  })

  if (sortBy.value === 'name') {
    list.sort((a, b) => a[0].localeCompare(b[0], 'zh-CN'))
  } else {
    list.sort((a, b) => b[1] - a[1])
  }
  return list
})

const totalPages = computed(() =>
  Math.max(1, Math.ceil(filteredFiles.value.length / pageSize.value)),
)

const pagedFiles = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredFiles.value.slice(start, start + pageSize.value)
})

const pageRangeStart = computed(() =>
  filteredFiles.value.length === 0 ? 0 : (currentPage.value - 1) * pageSize.value + 1,
)

const pageRangeEnd = computed(() =>
  Math.min(filteredFiles.value.length, currentPage.value * pageSize.value),
)

watch([searchQuery, selectedExt, sortBy, pageSize], () => {
  currentPage.value = 1
})

watch(totalPages, (tp) => {
  if (currentPage.value > tp) currentPage.value = tp
})

watch(extCounts, (list) => {
  if (selectedExt.value !== 'ALL' && !list.some(([ext]) => ext === selectedExt.value)) {
    selectedExt.value = 'ALL'
  }
})

function openDrawer(tab: 'file' | 'text' = 'file') {
  if (!uploading.value) {
    ingestTab.value = tab
  }
  drawerOpen.value = true
}

function closeDrawer() {
  drawerOpen.value = false
}

function resetFilters() {
  searchQuery.value = ''
  selectedExt.value = 'ALL'
}

function startTimer() {
  uploadSeconds.value = 0
  timer = window.setInterval(() => {
    uploadSeconds.value += 1
  }, 1000)
}

function stopTimer() {
  if (timer !== undefined) {
    clearInterval(timer)
    timer = undefined
  }
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function sharePercent(count: number): number {
  if (storeTotal.value <= 0) return 0
  return Math.max(2, Math.round((count / storeTotal.value) * 100))
}

function formatShare(count: number): string {
  if (storeTotal.value <= 0) return '0%'
  const pct = (count / storeTotal.value) * 100
  if (pct < 1) return '<1%'
  return `${Math.round(pct)}%`
}

function toggleSort() {
  sortBy.value = sortBy.value === 'chunks' ? 'name' : 'chunks'
}

function askAboutDoc(filename: string) {
  router.push({
    path: '/',
    query: { prompt: `请总结《${filename}》的核心内容` },
  })
}

async function refreshStore(notify = false) {
  const ok = await fetchStoreInfo()
  if (notify) {
    if (ok) ElMessage.success('库状态已刷新')
    else ElMessage.error(storeError.value || '刷新失败')
  }
}

function pickFile() {
  if (uploading.value) return
  fileInput.value?.click()
}

function hasFilePayload(e: DragEvent): boolean {
  return Array.from(e.dataTransfer?.types ?? []).includes('Files')
}

function onPageDragEnter(e: DragEvent) {
  if (!hasFilePayload(e)) return
  pageDragDepth.value += 1
}

function onPageDragLeave(e: DragEvent) {
  if (!hasFilePayload(e)) return
  pageDragDepth.value = Math.max(0, pageDragDepth.value - 1)
}

function onPageDrop(e: DragEvent) {
  pageDragDepth.value = 0
  if (uploading.value) return
  const files = Array.from(e.dataTransfer?.files ?? [])
  if (!files.length) return
  ingestTab.value = 'file'
  drawerOpen.value = true
  addFiles(files)
}

function onDropZoneEnter() {
  if (uploading.value) return
  dropDragDepth.value += 1
}

function onDropZoneLeave() {
  dropDragDepth.value = Math.max(0, dropDragDepth.value - 1)
}

function onDropZoneDrop(e: DragEvent) {
  dropDragDepth.value = 0
  pageDragDepth.value = 0
  if (uploading.value) return
  const files = Array.from(e.dataTransfer?.files ?? [])
  if (files.length) addFiles(files)
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''
  if (files.length) addFiles(files)
}

function isSupportedFile(filename: string): boolean {
  const dot = filename.lastIndexOf('.')
  if (dot < 0) return false
  return ALLOWED_EXTS.has(filename.slice(dot).toLowerCase())
}

function addFiles(files: File[]) {
  resultBanner.value = null
  const rejected: string[] = []

  for (const file of files) {
    if (!isSupportedFile(file.name)) {
      rejected.push(`${file.name}（不支持的格式）`)
      continue
    }
    if (file.size === 0) {
      rejected.push(`${file.name}（空文件）`)
      continue
    }
    if (file.size > MAX_BYTES) {
      rejected.push(`${file.name}（超过 10 MB）`)
      continue
    }

    const existingIdx = queue.value.findIndex((q) => q.file.name === file.name)
    const entry: QueuedFile = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      file,
      status: 'ready',
    }
    if (existingIdx >= 0) {
      queue.value.splice(existingIdx, 1, entry)
    } else {
      queue.value.push(entry)
    }
  }

  if (rejected.length > 0) {
    ElMessage.warning(`已跳过：${rejected.join('；')}`)
  }
}

function removeQueuedFile(id: string) {
  queue.value = queue.value.filter((q) => q.id !== id)
}

async function handleSubmit() {
  if (!canSubmit.value || uploading.value) return

  if (mode.value === 'replace' && storeTotal.value > 0) {
    try {
      await ElMessageBox.confirm(
        `清空重建会删除当前全部 ${fileCount.value} 份文档（共 ${storeTotal.value} 段），确认继续？`,
        '确认清空重建',
        {
          confirmButtonText: '确认清空并导入',
          cancelButtonText: '取消',
          type: 'warning',
        },
      )
    } catch {
      return
    }
  }

  if (ingestTab.value === 'file') {
    await uploadFileQueue()
  } else {
    await uploadPastedText()
  }
}

async function uploadFileQueue() {
  uploading.value = true
  resultBanner.value = null
  batchTotal.value = queue.value.length
  batchIndex.value = 0
  startTimer()

  let okCount = 0
  let totalChunksAdded = 0
  const failedNames: string[] = []

  try {
    for (let i = 0; i < queue.value.length; i++) {
      const item = queue.value[i]!
      batchIndex.value = i + 1
      item.status = 'uploading'
      item.message = '处理中…'

      const effectiveMode: IngestMode = mode.value === 'replace' && i === 0 ? 'replace' : 'append'

      try {
        const fd = new FormData()
        fd.append('file', item.file)
        fd.append('mode', effectiveMode)

        const res = await fetch('/api/ingest/file', {
          method: 'POST',
          body: fd,
        })
        const data = (await res.json().catch(() => ({}))) as Partial<IngestResult> & ApiError
        if (!res.ok) {
          throw new Error(data.detail || data.error || `HTTP ${res.status}`)
        }

        const chunks = data.chunks ?? 0
        okCount += 1
        totalChunksAdded += chunks
        item.status = 'done'
        item.message = `已切分 ${chunks} 段`
      } catch (e) {
        item.status = 'error'
        item.message = (e as Error).message
        failedNames.push(item.file.name)
      }
    }

    await fetchStoreInfo()

    if (failedNames.length === 0) {
      const summary =
        okCount === 1
          ? `入库完成：新增 ${totalChunksAdded} 段，库中共 ${storeTotal.value} 段`
          : `批量入库完成：${okCount} 份文档共 ${totalChunksAdded} 段，库中共 ${storeTotal.value} 段`
      resultBanner.value = { ok: true, text: summary }
      ElMessage.success('入库完成')
      queue.value = []
      if (mode.value === 'replace') mode.value = 'append'
    } else if (okCount > 0) {
      resultBanner.value = {
        ok: false,
        text: `成功 ${okCount} 份，失败 ${failedNames.length} 份（${failedNames.join('、')}）`,
      }
      queue.value = queue.value.filter((q) => q.status === 'error')
      ElMessage.warning('部分文档入库失败')
    } else {
      resultBanner.value = {
        ok: false,
        text: `入库失败：${queue.value[0]?.message || '请检查文件内容与后端服务'}`,
      }
      ElMessage.error('文档入库失败')
    }
  } finally {
    stopTimer()
    uploading.value = false
    batchIndex.value = 0
    batchTotal.value = 0
  }
}

async function uploadPastedText() {
  const content = pasteContent.value.trim()
  if (!content) return
  const filename = pasteFilename.value.trim() || `笔记_${new Date().toISOString().slice(0, 10)}.md`

  uploading.value = true
  resultBanner.value = null
  batchTotal.value = 1
  batchIndex.value = 1
  startTimer()

  try {
    const res = await fetch('/api/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        filename,
        content,
        mode: mode.value,
      }),
    })
    const data = (await res.json().catch(() => ({}))) as Partial<IngestResult> & ApiError
    if (!res.ok) {
      throw new Error(data.detail || data.error || `入库失败（HTTP ${res.status}）`)
    }

    await fetchStoreInfo()
    resultBanner.value = {
      ok: true,
      text: `${filename}：切分 ${data.chunks ?? 0} 段，库中共 ${data.total ?? storeTotal.value} 段`,
    }
    ElMessage.success('文本已写入知识库')
    pasteContent.value = ''
    pasteFilename.value = ''
    if (mode.value === 'replace') mode.value = 'append'
  } catch (e) {
    const msg = (e as Error).message
    resultBanner.value = { ok: false, text: msg }
    ElMessage.error(msg)
  } finally {
    stopTimer()
    uploading.value = false
    batchIndex.value = 0
    batchTotal.value = 0
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && drawerOpen.value) {
    closeDrawer()
  }
}

onMounted(() => {
  fetchStoreInfo()
  window.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  stopTimer()
  window.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped lang="scss">
.knowledge-view {
  flex: 1;
  min-height: 0;
  position: relative;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.kb-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px;
}

.kb-container {
  width: 100%;
  min-width: 0;
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.is-spinning {
  animation: spin 0.9s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- Compact stats strip ---------- */
.stats-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}

.stat-cell {
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-right: 1px solid var(--border);

  &:last-child {
    border-right: none;
  }
}

.stat-label {
  font-size: 12px;
  color: var(--text-muted);
}

.stat-value {
  font-family: var(--font-mono);
  font-size: 26px;
  font-weight: 500;
  line-height: 1.1;
  color: var(--text-primary);
}

/* ---------- Background upload status strip ---------- */
.bg-upload-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--accent-border);
  font-size: 13px;
  color: var(--text-primary);
}

.bg-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  flex-shrink: 0;
  animation: bgPulse 1.2s ease-in-out infinite;
}

@keyframes bgPulse {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

.bg-text {
  flex: 1;
  min-width: 0;
  font-variant-numeric: tabular-nums;
}

.bg-view-btn {
  height: 28px;
  padding: 0 10px;
  font-size: 12px;
}

/* ---------- Full-width Corpus Table Shell ---------- */
.corpus-shell {
  min-width: 0;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  width: 240px;
  max-width: 100%;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
  transition: border-color var(--dur-fast) var(--ease);

  &:focus-within {
    border-color: var(--border-focus);
  }
}

.search-icon {
  color: var(--text-muted);
}

.search-input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  color: var(--text-primary);
  font-family: inherit;
  font-size: 13px;

  &::placeholder {
    color: var(--text-muted);
  }

  &:focus-visible {
    outline: none;
  }
}

.search-clear {
  width: 20px;
  height: 20px;
  border: none;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;

  &:hover {
    color: var(--text-primary);
  }
}

.ext-filters {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.ext-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: 11px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease),
    border-color var(--dur-fast) var(--ease);

  &:hover {
    color: var(--text-secondary);
    background: var(--surface-raised);
  }

  &.is-active {
    background: var(--surface-raised);
    border-color: var(--border-strong);
    color: var(--text-primary);
  }
}

.pill-count {
  color: var(--text-muted);
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.toolbar-meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.sort-btn {
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);

  &:hover {
    color: var(--text-primary);
    border-color: var(--border-strong);
  }
}

/* ---------- High-density Table ---------- */
.doc-table {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.doc-thead,
.doc-tr {
  display: grid;
  grid-template-columns: 44px minmax(0, 1fr) 72px 92px 156px 80px;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
}

.doc-thead {
  height: 36px;
  border-bottom: 1px solid var(--border);
  background: var(--bg);
  font-size: 12px;
  color: var(--text-muted);
}

.doc-tr {
  min-height: 48px;
  padding-top: 6px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--border);
  transition: background-color var(--dur-fast) var(--ease);

  &:last-child {
    border-bottom: none;
  }

  &:hover {
    background: var(--surface-raised);

    .doc-ask-btn {
      color: var(--accent-text);
      border-color: var(--accent-border);
      background: var(--surface);
    }
  }
}

.col-idx {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.col-name {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.doc-name-text {
  min-width: 0;
  font-size: 13.5px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mobile-ext {
  display: none;
  padding: 2px 5px;
  border-radius: var(--radius-xs);
  border: 1px solid var(--border);
  background: var(--bg);
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--text-secondary);
  flex-shrink: 0;
}

.col-ext {
  display: flex;
  align-items: center;
}

.file-ext {
  padding: 2px 6px;
  border-radius: var(--radius-xs);
  border: 1px solid var(--border);
  background: var(--bg);
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--text-secondary);
  flex-shrink: 0;
}

.col-chunks {
  text-align: right;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-secondary);
}

.col-share {
  display: flex;
  align-items: center;
  gap: 10px;
}

.share-track {
  flex: 1;
  min-width: 0;
  height: 4px;
  border-radius: 2px;
  background: var(--bg);
  overflow: hidden;
}

.share-fill {
  height: 100%;
  border-radius: 2px;
  background: var(--accent);
  opacity: 0.85;
  transition: width var(--dur-slow) var(--ease);
}

.share-text {
  width: 36px;
  text-align: right;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.col-action {
  display: flex;
  justify-content: flex-end;
}

.doc-ask-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  padding: 0 9px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease),
    background-color var(--dur-fast) var(--ease);
}

/* ---------- Table footer & pagination ---------- */
.table-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  min-height: 44px;
  padding: 8px 16px;
  border-top: 1px solid var(--border);
  background: var(--bg);
}

.footer-hint {
  font-size: 12px;
  color: var(--text-muted);
}

.footer-range {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.pager {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-size-select {
  height: 28px;
  padding: 0 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 11px;
  cursor: pointer;
}

.pager-btn {
  height: 28px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);

  &:hover:not(:disabled) {
    color: var(--text-primary);
    border-color: var(--border-strong);
  }

  &:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
}

.pager-page {
  min-width: 44px;
  text-align: center;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-secondary);
}

/* ---------- Empty / Error states inside table ---------- */
.table-state {
  padding: 20px 16px;
}

.store-error-box {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--danger-subtle);
  border: 1px solid var(--danger-border);
  color: var(--danger);
  font-size: 13px;

  > span {
    flex: 1;
    min-width: 0;
  }
}

.retry-sm {
  height: 26px;
  padding: 0 10px;
  font-size: 12px;
}

.empty-corpus {
  padding: 56px 24px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.empty-icon-box {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
}

.empty-corpus-title {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.empty-corpus-desc {
  font-size: 13px;
  color: var(--text-muted);
}

.empty-actions {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
}

/* ---------- Full-page drop overlay ---------- */
.page-drop-overlay {
  position: absolute;
  inset: 0;
  z-index: 25;
  background: rgba(15, 15, 14, 0.82);
  backdrop-filter: blur(3px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  pointer-events: none;
}

.page-drop-card {
  width: 100%;
  max-width: 420px;
  padding: 36px 24px;
  border: 1.5px dashed var(--accent);
  border-radius: var(--radius-lg);
  background: var(--surface);
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.page-drop-icon {
  color: var(--accent);
}

.page-drop-title {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.page-drop-sub {
  font-size: 12px;
  color: var(--text-muted);
}

/* ---------- Slide-over Import Drawer ---------- */
.drawer-backdrop {
  position: fixed;
  inset: 0;
  z-index: 45;
  background: rgba(0, 0, 0, 0.56);
  backdrop-filter: blur(2px);
}

.import-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 50;
  width: min(460px, 100vw);
  background: var(--surface);
  border-left: 1px solid var(--border-strong);
  display: flex;
  flex-direction: column;
  transform: translateX(100%);
  pointer-events: none;
  transition: transform var(--dur-med) var(--ease);
  box-shadow: -16px 0 48px rgba(0, 0, 0, 0.5);

  &.is-open {
    transform: translateX(0);
    pointer-events: auto;
  }
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: var(--topbar-height);
  padding: 0 20px;
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
}

.drawer-title-group {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.drawer-title {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.drawer-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.drawer-close-btn {
  width: 28px;
  height: 28px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;

  &:hover {
    background: var(--surface-raised);
    color: var(--text-primary);
  }
}

.drawer-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.drawer-foot {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  padding: 12px 20px;
  border-top: 1px solid var(--border);
  background: var(--bg);
  flex-shrink: 0;
}

.drawer-submit-btn {
  min-width: 120px;
  height: 36px;
  padding: 0 16px;
}

/* ---------- Drawer internal controls ---------- */
.seg-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  padding: 3px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
}

.seg-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 30px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
  transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

  &:hover:not(:disabled) {
    color: var(--text-secondary);
  }

  &.is-active {
    background: var(--surface-raised);
    color: var(--text-primary);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }

  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

.ingest-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.drop-zone {
  padding: 28px 16px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--bg);
  text-align: center;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  transition: border-color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

  &:hover:not(.is-disabled) {
    border-color: var(--accent-border);
    background: rgba(224, 164, 88, 0.03);

    .drop-icon {
      color: var(--accent);
    }
  }

  &.is-dragging {
    border-style: solid;
    border-color: var(--accent);
    background: var(--accent-subtle);

    .drop-icon {
      color: var(--accent);
    }
  }

  &.is-disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }
}

.drop-icon {
  color: var(--text-muted);
  transition: color var(--dur-fast) var(--ease);
}

.drop-title {
  font-size: 14px;
  color: var(--text-primary);
}

.drop-tip {
  font-size: 12px;
  color: var(--text-muted);
}

.queue-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.queue-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);

  &.is-uploading {
    border-color: var(--accent-border);
  }

  &.is-done {
    border-color: var(--ok-border);
  }

  &.is-error {
    border-color: var(--danger-border);
  }
}

.queue-meta {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.queue-name {
  font-size: 13px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.queue-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.queue-item.is-done .queue-sub {
  color: var(--ok);
}

.queue-item.is-error .queue-sub {
  color: var(--danger);
}

.queue-remove {
  width: 24px;
  height: 24px;
  border: none;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;

  &:hover {
    background: var(--surface-raised);
    color: var(--text-primary);
  }
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.field-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.field-meta {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.text-input,
.text-area {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--bg);
  color: var(--text-primary);
  font-family: inherit;
  font-size: 13px;
  line-height: 1.6;
  transition: border-color var(--dur-fast) var(--ease);

  &::placeholder {
    color: var(--text-muted);
  }

  &:focus {
    border-color: var(--border-focus);
  }

  &:focus-visible {
    outline: none;
  }

  &:disabled {
    opacity: 0.6;
  }
}

.text-input {
  height: 36px;
}

.text-area {
  resize: vertical;
  min-height: 160px;
}

.mode-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}

.section-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.mode-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.mode-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
  text-align: left;
  font-family: inherit;
  cursor: pointer;
  transition: border-color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

  &:hover:not(:disabled) {
    border-color: var(--border-strong);
  }

  &.is-active {
    border-color: var(--accent-border);
    background: var(--accent-subtle);

    .radio-dot {
      border-color: var(--accent);
      background: var(--accent);
      box-shadow: inset 0 0 0 3px var(--bg);
    }
  }

  &.is-destructive.is-active {
    border-color: var(--danger-border);
    background: var(--danger-subtle);

    .radio-dot {
      border-color: var(--danger);
      background: var(--danger);
      box-shadow: inset 0 0 0 3px var(--bg);
    }

    .mode-name {
      color: var(--danger);
    }
  }

  &:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }
}

.radio-dot {
  width: 14px;
  height: 14px;
  margin-top: 2px;
  border-radius: 50%;
  border: 1.5px solid var(--border-strong);
  flex-shrink: 0;
  transition: border-color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);
}

.mode-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.mode-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
}

.mode-desc {
  font-size: 11px;
  line-height: 1.45;
  color: var(--text-muted);
}

.replace-caution {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--danger);
}

.pipeline-box {
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pipeline-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
}

.pipeline-label {
  color: var(--text-secondary);
}

.pipeline-time {
  font-family: var(--font-mono);
  color: var(--accent-text);
}

.pipeline-steps {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
}

.pipeline-step {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  border-radius: var(--radius-xs);
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 12px;
  color: var(--text-muted);

  &.is-done {
    border-color: var(--ok-border);
    color: var(--ok);
  }

  &.is-active {
    border-color: var(--accent-border);
    background: var(--accent-subtle);
    color: var(--accent-text);
  }
}

.stage-idx {
  font-family: var(--font-mono);
  font-size: 11px;
}

.result-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  font-size: 13px;

  &.is-ok {
    background: var(--ok-subtle);
    border: 1px solid var(--ok-border);
    color: var(--ok);
  }

  &.is-error {
    background: var(--danger-subtle);
    border: 1px solid var(--danger-border);
    color: var(--danger);
  }
}

.result-text {
  flex: 1;
  min-width: 0;
  line-height: 1.5;
  word-break: break-word;
}

.result-close {
  width: 22px;
  height: 22px;
  border: none;
  border-radius: var(--radius-xs);
  background: transparent;
  color: currentColor;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0.75;

  &:hover {
    opacity: 1;
  }
}

/* ---------- Responsive ---------- */
@media (max-width: 900px) {
  .doc-thead,
  .doc-tr {
    grid-template-columns: 36px minmax(0, 1fr) 76px 116px 72px;
  }

  .col-ext {
    display: none;
  }

  .mobile-ext {
    display: inline-flex;
  }
}

@media (max-width: 680px) {
  .kb-scroll {
    padding: 16px;
  }

  .hide-xs {
    display: none;
  }

  .stats-strip {
    grid-template-columns: 1fr;
  }

  .stat-cell {
    flex-direction: row;
    align-items: baseline;
    justify-content: space-between;
    border-right: none;
    border-bottom: 1px solid var(--border);
    padding: 12px 16px;

    &:last-child {
      border-bottom: none;
    }
  }

  .stat-value {
    font-size: 20px;
  }

  .search-box {
    width: 100%;
  }

  .toolbar-right {
    width: 100%;
    justify-content: space-between;
  }

  .doc-thead {
    display: none;
  }

  .doc-tr {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 8px;
    padding: 12px 14px;
  }

  .col-idx,
  .col-ext,
  .col-share {
    display: none;
  }

  .col-chunks {
    grid-column: 1;
    text-align: left;
    color: var(--text-muted);
  }

  .col-action {
    grid-row: 1 / span 2;
    grid-column: 2;
    align-self: center;
  }

  .mode-grid {
    grid-template-columns: 1fr;
  }

  .pipeline-steps {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
