import { ref, computed } from 'vue'
import type { ApiError, StoreInfo } from '@/types/knowledge'

export type ServerStatus = 'checking' | 'online' | 'offline'

// Shared singleton state across SideNav, Chat, and Knowledge
const storeTotal = ref(0)
const storeFiles = ref<Record<string, number>>({})
const storeLoading = ref(false)
const storeError = ref('')
const storeLoaded = ref(false)
const serverStatus = ref<ServerStatus>('checking')

const fileEntries = computed(() =>
  Object.entries(storeFiles.value).sort((a, b) => b[1] - a[1]),
)

const fileCount = computed(() => Object.keys(storeFiles.value).length)

async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch('/api/ping')
    if (res.ok) {
      serverStatus.value = 'online'
      return true
    }
    serverStatus.value = 'offline'
    return false
  } catch {
    serverStatus.value = 'offline'
    return false
  }
}

async function fetchStoreInfo(): Promise<boolean> {
  storeLoading.value = true
  try {
    const res = await fetch('/api/store')
    const data = (await res.json().catch(() => ({}))) as Partial<StoreInfo> & ApiError
    if (!res.ok || data.ok === false) {
      throw new Error(data.detail || data.error || `查询失败（HTTP ${res.status}）`)
    }
    storeTotal.value = data.total ?? 0
    storeFiles.value = data.files ?? {}
    storeError.value = ''
    storeLoaded.value = true
    serverStatus.value = 'online'
    return true
  } catch (e) {
    storeError.value = (e as Error).message
    // Distinguish server-down from API error via ping
    await checkHealth()
    return false
  } finally {
    storeLoading.value = false
  }
}

export function useStoreInfo() {
  return {
    storeTotal,
    storeFiles,
    storeLoading,
    storeError,
    storeLoaded,
    serverStatus,
    fileEntries,
    fileCount,
    checkHealth,
    fetchStoreInfo,
  }
}
