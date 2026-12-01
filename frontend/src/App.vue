<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { FrappeUIProvider } from 'frappe-ui'
import BottomNav from './components/BottomNav.vue'
import UpdateBanner from './components/UpdateBanner.vue'

const route = useRoute()
const withNav = computed(() => !['Login', 'NoAccess', 'NotFound'].includes(String(route.name)))
// a page that uses the width of a wide screen (tables, a side panel) says so in its route meta
const wide = computed(() => !!route.meta.wide)
</script>

<template>
  <FrappeUIProvider>
    <!-- Phone UI: on a wide screen the same UI sits in a centered 480 px column, except a `wide` page. -->
    <div class="min-h-dvh bg-card-section">
      <div
        class="app-column relative mx-auto flex min-h-dvh w-full flex-col bg-card-canvas text-card-ink shadow-sm"
        :class="wide ? 'max-w-[480px] lg:max-w-[1280px]' : 'max-w-[480px]'"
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
        <BottomNav v-if="withNav" :class="wide ? 'lg:hidden' : ''" />
      </div>
    </div>
  </FrappeUIProvider>
</template>
