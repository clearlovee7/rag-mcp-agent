<template>
  <div class="knowledge-page">
    <SideNav />

    <div class="knowledge-main">
      <header class="page-top">
        <div class="top-info">
          <span class="top-eyebrow">KNOWLEDGE</span>
          <h2 class="top-title">知识库</h2>
          <span class="top-meta">{{ storeTotal }} 段片段</span>
        </div>
      </header>

      <div class="page-body" v-loading="uploading" :element-loading-text="loadingText">
        <section class="card upload-card">
          <div class="card-head">
            <span class="card-title">上传文档</span>
            <span class="card-sub">解析 → 切分 → 向量化 → 入库</span>
          </div>

          <div class="drop-zone" :class="{ dragging, 'has-file': !!selectedFile }" @click="pickFile"
            @dragover.prevent="dragging = true" @dragleave.prevent="dragging = false" @drop.prevent="onDrop">
            <input ref="fileInput" type="file" accept=".md,.txt,.text,.pdf,.docx" hidden @change="onFileChange" />

            <template v-if="!selectedFile">
              <el-icon class="drop-icon">
                <UploadFilled />
              </el-icon>
              <p class="drop-title">拖拽文件到这里，或点击选择</p>
              <p class="drop-tip">支持 .md / .txt / .pdf / .docx · 单文件 ≤ 10MB</p>
            </template>

            <template v-else>
              <el-icon class="drop-icon picked">
                <Document />
              </el-icon>
              <p class="drop-title">{{ selectedFile.name }}</p>
              <p class="drop-tip">
                {{ (selectedFile.size / 1024).toFixed(1) }} KB · 点击可重新选择
              </p>

              <!-- 取消选择：上传中不显示，避免和"处理中"状态打架 -->
              <button v-if="!uploading" class="clear-btn" type="button" title="取消选择" @click.stop="clearFile">
                <el-icon>
                  <Close />
                </el-icon>
              </button>
            </template>
          </div>

          <div class="mode-row">
            <span class="row-label">入库模式</span>
            <el-radio-group v-model="mode" size="small" class="mode-radio">
              <el-radio value="append">追加到现有库</el-radio>
              <el-radio value="replace">清空重建</el-radio>
            </el-radio-group>
          </div>

          <el-button type="primary" class="submit-btn" :loading="uploading" :disabled="!selectedFile || uploading"
            @click="doUpload">
            {{ uploading ? '处理中…' : '开始入库' }}
          </el-button>

          <p v-if="uploading" class="upload-hint">
            正在解析文件 → 切分 → 向量化 → 写入。文档越大越慢，通常 5–30 秒。
          </p>

          <el-alert v-if="result" :title="result.text" :type="result.ok ? 'success' : 'error'" :closable="false"
            show-icon class="result" />
        </section>

        <section class="card store-panel">
          <div class="card-head store-head">
            <span class="card-title">库内容</span>
            <span class="store-summary">{{ storeTotal }} 段 · {{ fileEntries.length }} 个文件</span>
            <button class="ghost-btn refresh-btn" type="button" @click="loadStoreInfo(true)">刷新</button>
          </div>

          <p v-if="storeError" class="store-error">库状态读取失败：{{ storeError }}</p>

          <p v-if="fileEntries.length === 0" class="store-empty">库里还没有内容，先上传一份文档</p>

          <ul v-else class="store-list">
            <li v-for="[name, n] in fileEntries" :key="name" class="store-item">
              <span class="store-name" :title="name">{{ name }}</span>
              <span class="store-count">{{ n }} 段</span>
            </li>
          </ul>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import SideNav from '@/components/SideNav.vue'
import type { ApiError, IngestMode, IngestResult, StoreInfo } from '@/types/knowledge'

const fileInput = ref<HTMLInputElement | null>(null)
const selectedFile = ref<File | null>(null)
const mode = ref<IngestMode>('append')
const dragging = ref(false)
const uploading = ref(false)
const uploadSeconds = ref(0)
const storeTotal = ref(0)
const storeFiles = ref<Record<string, number>>({})
const storeError = ref('')
const result = ref<{ ok: boolean; text: string } | null>(null)

let timer: number | undefined      // 秒表句柄，组件卸载时要清掉，否则定时器泄漏

// 加载遮罩上的文字：超过 1 秒就带上已用时间，让用户确认请求还在推进
const loadingText = computed(() =>
  uploadSeconds.value > 0
    ? `正在解析、切分、向量化… 已用 ${uploadSeconds.value} 秒`
    : '正在解析、切分、向量化…',
)

function startTimer() {
  uploadSeconds.value = 0
  timer = window.setInterval(() => { uploadSeconds.value += 1 }, 1000)   // 每 1 秒 +1
}

function stopTimer() {
  if (timer !== undefined) {
    clearInterval(timer)
    timer = undefined
  }
}

// 切换页面时组件被销毁，定时器必须手动清理
onUnmounted(stopTimer)

// 文件名 → 段数，按段数从多到少排
const fileEntries = computed(() =>
  Object.entries(storeFiles.value).sort((a, b) => b[1] - a[1]),
)


onMounted(() => {
  loadStoreInfo()
})

// 查库状态：总段数 + 每个文件多少段。notify=true 时失败会弹提示（手动刷新用）
async function loadStoreInfo(notify = false) {
  try {
    const res = await fetch('/api/store')
    const data = (await res.json().catch(() => ({}))) as Partial<StoreInfo> & ApiError
    if (!res.ok || data.ok === false) {
      throw new Error(data.detail || `查询失败（HTTP ${res.status}）`)
    }
    storeTotal.value = data.total ?? 0
    storeFiles.value = data.files ?? {}
    storeError.value = ''
  } catch (e) {
    storeError.value = (e as Error).message
    if (notify) ElMessage.error({ message: storeError.value, duration: 4000 })
  }
}


function pickFile() {
  fileInput.value?.click()
}

function onFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file) setFile(file)
}

function onDrop(e: DragEvent) {
  dragging.value = false
  const file = e.dataTransfer?.files?.[0]
  if (file) setFile(file)
}

function setFile(file: File) {
  selectedFile.value = file
  result.value = null
}

// 取消已选文件，回到"拖拽/点击选择"的空状态
function clearFile() {
  selectedFile.value = null                        // 清掉已选文件，模板立刻切回空状态
  result.value = null                              // 上一次的入库结果一并清掉，避免空状态配旧结果
  if (fileInput.value) fileInput.value.value = ''  // 必须清空 input，否则再选同一个文件不会触发 change
}

// 上传文件 → multipart → 后端解析 + 切分入库
async function doUpload() {
  const file = selectedFile.value
  if (!file || uploading.value) return

  // 前端先拦一次：省掉一次白跑的请求，也不用等 10MB 传完才被后端拒
  if (file.size > 10 * 1024 * 1024) {
    const msg = `文件 ${(file.size / 1024 / 1024).toFixed(1)} MB，超过 10MB 上限`
    result.value = { ok: false, text: msg }
    ElMessage.error({ message: msg, duration: 4000 })
    return
  }

  uploading.value = true
  result.value = null
  startTimer()                             // 开始计时，遮罩上会显示已用秒数

  try {
    // FormData 是浏览器原生的"多字段 + 文件"容器，对应后端的 multipart/form-data
    const fd = new FormData()
    fd.append('file', file)          // 文件字段：后端用 file: UploadFile = File(...) 接
    fd.append('mode', mode.value)    // 普通字段：后端用 mode: str = Form(...) 接

    const res = await fetch('/api/ingest/file', {   // 走新端点，不再是 /api/ingest
      method: 'POST',
      body: fd,                                     // 直接给 FormData，不要 JSON.stringify
      // 不要写 headers：浏览器会自动设置 Content-Type: multipart/form-data; boundary=xxx
      // 手动设了 Content-Type，boundary 就丢了，后端解析不出文件，报 422 Field required
    })

    const data = (await res.json().catch(() => ({}))) as Partial<IngestResult> & ApiError
    if (!res.ok) throw new Error(data.detail || data.error || `入库失败（HTTP ${res.status}）`)

    // 后端会回 filename，优先用它；老版本没这个字段时退回本地文件名
    const text = `${data.filename || file.name}：切成 ${data.chunks} 段，库共 ${data.total} 段`
    result.value = { ok: true, text }
    ElMessage.success({ message: '入库成功', duration: 2500 })
    selectedFile.value = null
    await loadStoreInfo()                    // 刷新库内容列表
  } catch (e) {
    const msg = (e as Error).message
    result.value = { ok: false, text: msg }
    ElMessage.error({ message: msg, duration: 4000 })
  } finally {
    stopTimer()                            // 成功或失败都要停表
    uploading.value = false
  }
}
</script>

<style lang="scss">
.knowledge-page {
  width: 100%;
  height: 100vh;
  background:
    radial-gradient(1100px 520px at 88% -12%, rgba(240, 179, 92, .06), transparent 62%),
    var(--bg);
  display: flex;
  overflow: hidden;
}

.knowledge-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

/* ---------- 主体：左右两张卡片 ---------- */
.page-body {
  flex: 1;
  overflow-y: auto;
  padding: 28px;
  width: 100%;
  max-width: 1080px;
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, .92fr);
  gap: 20px;
  align-items: start;

  &::-webkit-scrollbar {
    width: 8px;
  }

  &::-webkit-scrollbar-thumb {
    background: var(--line-2);
    border: 2px solid var(--bg);
    border-radius: 4px;
  }
}

/* 上传遮罩统一成深色，避免默认浅色盖住主题 */
.page-body .el-loading-mask {
  background-color: rgba(9, 9, 11, .72);
  backdrop-filter: blur(2px);
  border-radius: 16px;
}

.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 18px 40px -32px rgba(0, 0, 0, .9), inset 0 1px 0 rgba(255, 255, 255, .02);
}

.card-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 16px;
}

.card-title {
  font-size: 13px;
  font-weight: 600;
  letter-spacing: .02em;
  color: var(--text);
}

.card-sub {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: .02em;
  color: var(--text-3);
}

/* ---------- 拖拽上传 ---------- */
.drop-zone {
  position: relative;
  padding: 38px 20px;
  border: 1px dashed var(--line-2);
  border-radius: 12px;
  background: var(--bg);
  overflow: hidden;
  text-align: center;
  cursor: pointer;
  transition: border-color .18s, background .18s;

  &::before {
    content: '';
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image: radial-gradient(rgba(255, 255, 255, .05) 1px, transparent 1px);
    background-size: 16px 16px;
  }

  > :not(.clear-btn) {
    position: relative;
  }

  &:hover {
    border-color: var(--accent-line);
    background: #0c0c0f;
  }

  &.dragging {
    border-style: solid;
    border-color: var(--accent);
    background: var(--accent-dim);
  }

  &.has-file {
    border-style: solid;
    border-color: var(--accent-line);
  }
}

.drop-icon {
  font-size: 28px;
  color: var(--text-3);
  margin-bottom: 12px;
  transition: color .18s, transform .18s;

  &.picked {
    color: var(--accent);
  }
}

.drop-zone:hover .drop-icon:not(.picked) {
  color: var(--text-2);
  transform: translateY(-2px);
}

.drop-title {
  font-size: 13.5px;
  color: var(--text);
  margin-bottom: 7px;
  word-break: break-all;
}

.drop-tip {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: .02em;
  color: var(--text-3);
}

.clear-btn {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 26px;
  height: 26px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
  transition: background .15s, color .15s;

  &:hover {
    background: var(--surface-2);
    color: var(--text);
  }
}

/* ---------- 入库模式与提交 ---------- */
.mode-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

.row-label {
  font-size: 12.5px;
  color: var(--text-2);
}

.mode-radio {
  .el-radio {
    margin-right: 14px;
    height: auto;
  }

  .el-radio:last-child {
    margin-right: 0;
  }

  .el-radio__label {
    padding-left: 6px;
    font-size: 12.5px;
    color: var(--text-2);
  }

  .el-radio__input.is-checked + .el-radio__label {
    color: var(--accent-2);
  }
}

.submit-btn {
  width: 100%;
  height: 42px;
  margin-top: 16px;
  border: none;
  border-radius: 10px;
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: .02em;
  box-shadow: 0 10px 24px -14px rgba(240, 179, 92, .6);
}

.upload-hint {
  margin-top: 10px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--text-3);
}

.result {
  margin-top: 14px;
  border-radius: 10px;
}

/* ---------- 库内容面板 ---------- */
.store-panel {
  padding-bottom: 14px;
}

.store-head {
  align-items: center;
  margin-bottom: 12px;
}

.store-summary {
  flex: 1;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-3);
}

.refresh-btn {
  height: 26px;
  padding: 0 9px;
  font-size: 11px;
}

.store-empty {
  margin-top: 8px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-3);
}

.store-error {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--danger);
}

.store-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.store-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 12px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  border-radius: 9px;
  transition: border-color .15s, background .15s;

  &:hover {
    background: var(--surface-3);
    border-color: var(--line-2);
  }
}

.store-name {
  min-width: 0;
  font-size: 12.5px;
  color: var(--text-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.store-count {
  flex-shrink: 0;
  padding: 2px 8px;
  border: 1px solid var(--accent-line);
  border-radius: 999px;
  background: var(--accent-dim);
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--accent-2);
}

/* ---------- 窄屏 ---------- */
@media (max-width: 960px) {
  .page-body {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .page-body {
    padding: 18px;
  }
}
</style>
