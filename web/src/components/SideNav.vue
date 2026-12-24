<template>
  <aside class="side-nav">
    <div class="brand">
      <span class="brand-mark"><span class="brand-core"></span></span>
      <div class="brand-text">
        <span class="brand-name">RAG Chat</span>
        <span class="brand-sub">知识库助手</span>
      </div>
    </div>

    <p class="nav-label">Workspace</p>

    <el-menu :default-active="route.path" router class="side-menu">
      <el-menu-item index="/">
        <el-icon><ChatDotRound /></el-icon>
        <span>对话</span>
      </el-menu-item>
      <el-menu-item index="/knowledge">
        <el-icon><Folder /></el-icon>
        <span>知识库</span>
      </el-menu-item>
    </el-menu>

    <div class="side-foot">
      <span class="pulse"></span>
      <span>SSE · 实时流式</span>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<style lang="scss">
.side-nav {
  width: 232px;
  flex-shrink: 0;
  background: linear-gradient(180deg, #0d0d10 0%, #0a0a0c 100%);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
}

/* ---------- 品牌 ---------- */
.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 20px 20px 19px;
  border-bottom: 1px solid var(--line);
}

.brand-mark {
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--accent-line);
  border-radius: 9px;
  background: var(--accent-dim);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, .05);
}

.brand-core {
  width: 7px;
  height: 7px;
  border-radius: 2px;
  background: var(--accent);
  transform: rotate(45deg);
  box-shadow: 0 0 10px var(--accent-glow);
}

.brand-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.brand-name {
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: .04em;
  color: var(--text);
}

.brand-sub {
  font-size: 10.5px;
  letter-spacing: .02em;
  color: var(--text-3);
}

/* ---------- 导航标签 ---------- */
.nav-label {
  padding: 18px 20px 6px;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: .16em;
  text-transform: uppercase;
  color: var(--text-3);
}

/* ---------- 菜单 ---------- */
.side-menu {
  --el-menu-bg-color: transparent;
  --el-menu-hover-bg-color: transparent;
  flex: 1;
  border-right: none;
  background: transparent;
  padding: 2px 0;
}

.side-menu .el-menu-item {
  height: 40px;
  line-height: 40px;
  margin: 2px 12px;
  padding-left: 14px !important;
  border-radius: 10px;
  font-size: 13px;
  color: var(--text-2);
  position: relative;
  transition: color .15s, background .15s;
}

.side-menu .el-menu-item .el-icon {
  font-size: 15px;
  width: 15px;
  margin-right: 9px;
}

.side-menu .el-menu-item:hover {
  background: var(--surface-2);
  color: var(--text);
}

.side-menu .el-menu-item.is-active {
  background: linear-gradient(90deg, var(--accent-dim), rgba(240, 179, 92, .02));
  color: var(--accent-2);
  font-weight: 500;
}

.side-menu .el-menu-item.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 11px;
  bottom: 11px;
  width: 2px;
  border-radius: 2px;
  background: var(--accent);
  box-shadow: 0 0 8px var(--accent-glow);
}

/* ---------- 底部状态 ---------- */
.side-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 20px;
  border-top: 1px solid var(--line);
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: .02em;
  color: var(--text-3);
}

.pulse {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--ok);
  box-shadow: 0 0 8px rgba(99, 214, 154, .6);
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {

  0%,
  100% {
    opacity: 1;
  }

  50% {
    opacity: .3;
  }
}
</style>
