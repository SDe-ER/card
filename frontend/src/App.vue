<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { FrappeUIProvider } from 'frappe-ui'
import BottomNav from './components/BottomNav.vue'
import UpdateBanner from './components/UpdateBanner.vue'

const route = useRoute()
const withNav = computed(() => !['Login', 'NoAccess', 'NotFound'].includes(String(route.name)))
</script>

<template>
  <FrappeUIProvider>
    <!-- Phone UI only: on a wide screen the same UI sits in a centered 480 px column. -->
    <div class="min-h-dvh bg-card-section">
      <div
        class="app-column relative mx-auto flex min-h-dvh w-full max-w-[480px] flex-col bg-card-canvas text-card-ink shadow-sm"
      >
        <UpdateBanner />
        <main class="flex-1 overflow-x-clip" :class="withNav ? 'pb-nav' : ''">
          <RouterView v-slot="{ Component, route: current }">
            <!-- one root element per page: the transition slides it in from the inline end -->
            <Transition name="page" mode="out-in">
              <div :key="current.path">
                <component :is="Component" />
              </div>
            </Transition>
          </RouterView>
        </main>
        <BottomNav v-if="withNav" />
      </div>
    </div>
  </FrappeUIProvider>
</template>
