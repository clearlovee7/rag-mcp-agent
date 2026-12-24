<template>
  <RouterView />
</template>

<script setup lang="ts">
import { RouterView } from 'vue-router'
</script>

<style lang="scss">
:root {
  color-scheme: dark;

  --bg: #09090b;
  --surface: #101013;
  --surface-2: #16161a;
  --surface-3: #1e1e24;

  --line: #232329;
  --line-2: #34343d;

  --text: #ece9e2;
  --text-2: #a09e99;
  --text-3: #6a6870;

  --accent: #f0b35c;
  --accent-2: #ffd28f;
  --accent-dim: rgba(240, 179, 92, .10);
  --accent-line: rgba(240, 179, 92, .30);
  --accent-glow: rgba(240, 179, 92, .20);

  --ok: #63d69a;
  --danger: #f2735f;

  /* Element Plus 主色统一成同一套琥珀色 */
  --el-color-primary: #f0b35c;
  --el-color-primary-light-3: #c9944c;
  --el-color-primary-light-5: #8e6c3a;
  --el-color-primary-light-7: #4d3c23;
  --el-color-primary-light-8: #352a19;
  --el-color-primary-light-9: #1f1910;
  --el-color-primary-dark-2: #ffd28f;

  --font-mono: 'JetBrains Mono Variable', ui-monospace, SFMono-Regular, Consolas, monospace;
  --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", system-ui, sans-serif;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

html,
body,
#app {
  height: 100%;
}

body {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: optimizeLegibility;
}

::selection {
  background: rgba(240, 179, 92, .28);
  color: #fff;
}

/* ---------- 页面顶栏：对话页与知识库页共用 ---------- */
.page-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: 60px;
  padding: 0 28px;
  border-bottom: 1px solid var(--line);
  flex-shrink: 0;
}

.top-info {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.top-eyebrow {
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: .16em;
  color: var(--accent);
  opacity: .7;
}

.top-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: .02em;
  color: var(--text);
}

.top-meta {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-3);
}

/* 顶栏上的幽灵按钮 */
.ghost-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--text-3);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: color .15s, background .15s, border-color .15s;

  &:hover {
    color: var(--text-2);
    background: var(--surface-2);
    border-color: var(--line);
  }

  .el-icon {
    font-size: 13px;
  }
}
</style>
