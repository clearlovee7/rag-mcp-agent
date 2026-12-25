<template>
  <aside class="side-nav" :class="{ 'is-open': mobileNavOpen }" aria-label="主导航">
    <div class="brand-row">
      <RouterLink to="/" class="brand" @click="closeMobileNav">
        <span class="brand-mark">
          <AppIcon name="brand" :size="18" />
        </span>
        <div class="brand-copy">
          <span class="brand-name">RAG Chat</span>
          <span class="brand-sub">知识库工作台</span>
        </div>
      </RouterLink>

      <button
        type="button"
        class="close-drawer-btn"
        aria-label="关闭导航"
        @click="closeMobileNav"
      >
        <AppIcon name="x" :size="16" />
      </button>
    </div>

    <nav class="nav-body">
      <div class="nav-group">
        <p class="nav-heading">工作区</p>
        <RouterLink
          to="/"
          class="nav-item"
          :class="{ 'is-active': route.path === '/' }"
          @click="closeMobileNav"
        >
          <span class="nav-icon"><AppIcon name="chat" :size="16" /></span>
          <span class="nav-label">对话</span>
        </RouterLink>

        <RouterLink
          to="/knowledge"
          class="nav-item"
          :class="{ 'is-active': route.path === '/knowledge' }"
          @click="closeMobileNav"
        >
          <span class="nav-icon"><AppIcon name="folder" :size="16" /></span>
          <span class="nav-label">知识库</span>
          <span v-if="storeLoaded" class="nav-count tnum">{{ storeTotal }}</span>
        </RouterLink>
      </div>

      <div class="nav-group corpus-group">
        <div class="nav-heading-row">
          <p class="nav-heading">已索引文档</p>
          <span v-if="storeLoaded" class="heading-meta tnum">{{ fileCount }} 份</span>
        </div>

        <div v-if="!storeLoaded && storeLoading" class="corpus-note">读取库状态…</div>
        <div v-else-if="fileEntries.length === 0" class="corpus-empty">
          <p class="corpus-note">暂未入库文档</p>
          <RouterLink to="/knowledge" class="corpus-link" @click="closeMobileNav">
            前往上传
          </RouterLink>
        </div>

        <ul v-else class="corpus-list">
          <li v-for="[name, count] in previewFiles" :key="name" class="corpus-row">
            <RouterLink
              :to="{ path: '/', query: { prompt: `请概括《${name}》的核心内容` } }"
              class="corpus-item"
              :title="`围绕「${name}」提问（${count} 段）`"
              @click="closeMobileNav"
            >
              <span class="corpus-name">{{ name }}</span>
              <span class="corpus-chunks tnum">{{ count }}</span>
            </RouterLink>
          </li>
          <li v-if="fileEntries.length > 5" class="corpus-more">
            <RouterLink to="/knowledge" class="corpus-link" @click="closeMobileNav">
              查看全部 {{ fileEntries.length }} 份文档
            </RouterLink>
          </li>
        </ul>
      </div>
    </nav>

    <div class="side-foot">
      <button
        type="button"
        class="status-btn"
        :title="statusTitle"
        @click="refreshStatus"
      >
        <span class="status-dot" :class="`is-${serverStatus}`"></span>
        <span class="status-text">{{ statusLabel }}</span>
        <span class="status-protocol">SSE</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, RouterLink } from 'vue-router'
import AppIcon from '@/components/AppIcon.vue'
import { useLayout } from '@/composables/useLayout'
import { useStoreInfo } from '@/composables/useStoreInfo'

const route = useRoute()
const { mobileNavOpen, closeMobileNav } = useLayout()
const {
  storeTotal,
  storeLoaded,
  storeLoading,
  serverStatus,
  fileEntries,
  fileCount,
  fetchStoreInfo,
} = useStoreInfo()

const previewFiles = computed(() => fileEntries.value.slice(0, 5))

const statusLabel = computed(() => {
  if (serverStatus.value === 'online') return '后端已连接'
  if (serverStatus.value === 'offline') return '后端未连接'
  return '检测连接…'
})

const statusTitle = computed(() =>
  serverStatus.value === 'offline' ? '点击重新检测后端服务' : '点击刷新知识库与服务状态',
)

function refreshStatus() {
  fetchStoreInfo()
}
</script>

<style scoped lang="scss">
.side-nav {
  width: var(--sidebar-width);
  flex-shrink: 0;
  background: var(--bg-deep);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  height: 100%;
  user-select: none;
}

.brand-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: var(--topbar-height);
  padding: 0 16px;
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  min-width: 0;
}

.brand-mark {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-md);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.brand-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.brand-name {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.1;
  color: var(--text-primary);
}

.brand-sub {
  font-size: 11px;
  line-height: 1.1;
  color: var(--text-muted);
}

.close-drawer-btn {
  display: none;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;

  &:hover {
    background: var(--surface-raised);
    color: var(--text-primary);
  }
}

.nav-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 12px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.nav-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-heading-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px 4px;
}

.nav-heading {
  padding: 0 8px 4px;
  font-size: 12px;
  font-weight: 400;
  color: var(--text-muted);
}

.nav-heading-row .nav-heading {
  padding: 0;
}

.heading-meta {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 36px;
  padding: 0 10px;
  border-radius: var(--radius-md);
  border: 1px solid transparent;
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 14px;
  font-weight: 400;
  transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease),
    border-color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface);
    color: var(--text-primary);
  }

  &.is-active {
    background: var(--surface-raised);
    border-color: var(--border);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
    color: var(--text-primary);
    font-weight: 500;

    .nav-icon {
      color: var(--accent);
    }
  }
}

.nav-icon {
  width: 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  flex-shrink: 0;
}

.nav-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-count {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-muted);
}

.corpus-group {
  min-height: 0;
}

.corpus-empty {
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.corpus-note {
  padding: 4px 8px;
  font-size: 12px;
  color: var(--text-muted);
}

.corpus-empty .corpus-note {
  padding: 0;
}

.corpus-link {
  font-size: 12px;
  color: var(--accent-text);
  text-decoration: none;

  &:hover {
    text-decoration: underline;
    text-underline-offset: 3px;
  }
}

.corpus-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.corpus-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 32px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 13px;
  transition: color var(--dur-fast) var(--ease), background-color var(--dur-fast) var(--ease);

  &:hover {
    background: var(--surface);
    color: var(--text-primary);
  }
}

.corpus-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.corpus-chunks {
  flex-shrink: 0;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

.corpus-more {
  padding: 6px 8px 0;
}

.side-foot {
  padding: 12px;
  border-top: 1px solid var(--border);
  flex-shrink: 0;
}

.status-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  padding: 0 8px;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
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
    color: var(--text-secondary);
  }
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--text-muted);

  &.is-online {
    background: var(--ok);
  }

  &.is-offline {
    background: var(--danger);
  }
}

.status-text {
  flex: 1;
  text-align: left;
  white-space: nowrap;
}

.status-protocol {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
}

@media (max-width: 860px) {
  .side-nav {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    z-index: 40;
    transform: translateX(-100%);
    transition: transform var(--dur-med) var(--ease);
    box-shadow: 16px 0 40px rgba(0, 0, 0, 0.45);

    &.is-open {
      transform: translateX(0);
    }
  }

  .close-drawer-btn {
    display: inline-flex;
  }
}
</style>
