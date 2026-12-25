<template>
  <div class="app-shell">
    <SideNav />

    <div
      v-if="mobileNavOpen"
      class="nav-backdrop"
      aria-hidden="true"
      @click="closeMobileNav"
    ></div>

    <div class="app-viewport">
      <RouterView v-slot="{ Component }">
        <KeepAlive include="ChatView">
          <component :is="Component" />
        </KeepAlive>
      </RouterView>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { RouterView } from 'vue-router'
import SideNav from '@/components/SideNav.vue'
import { useLayout } from '@/composables/useLayout'
import { useStoreInfo } from '@/composables/useStoreInfo'

const { mobileNavOpen, closeMobileNav } = useLayout()
const { fetchStoreInfo } = useStoreInfo()

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && mobileNavOpen.value) {
    closeMobileNav()
  }
}

onMounted(() => {
  fetchStoreInfo()
  window.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped lang="scss">
.app-shell {
  display: flex;
  width: 100%;
  height: 100vh;
  height: 100dvh;
  background: var(--bg);
  overflow: hidden;
  position: relative;
}

.app-viewport {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.nav-backdrop {
  display: none;
}

@media (max-width: 860px) {
  .nav-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 30;
    background: rgba(0, 0, 0, 0.56);
    backdrop-filter: blur(2px);
  }
}
</style>
