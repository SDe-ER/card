<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { __ } from '../i18n'
import { getSessionContext } from '../data/session'
import { badgeText, refreshUnread, unread } from '../data/notifications'

// The bell of the shell: the unread count of the user's in-app notifications (issue #360). A catalog
// viewer has no inbox, so no bell. The count is asked again on each page change (at most every 30 s).
const route = useRoute()
const shown = ref(false)
getSessionContext()
  .then((ctx) => (shown.value = !!ctx && !ctx.catalog_only))
  .catch(() => (shown.value = false))
watch(
  () => [shown.value, route?.path],
  () => {
    if (shown.value) refreshUnread()
  },
  { immediate: true },
)
const label = computed(() =>
  unread.value
    ? __('Notifications, {0} unread', [unread.value], 'Card Mobile')
    : __('Notifications', [], 'Card Mobile'),
)
</script>

<template>
  <RouterLink
    v-if="shown"
    :to="{ name: 'Notifications' }"
    class="press relative flex size-11 items-center justify-center rounded-control"
    :aria-label="label"
    data-testid="bell"
  >
    <span class="lucide-bell size-5" aria-hidden="true" />
    <span
      v-if="unread"
      class="absolute end-1 top-1 flex min-w-[1.125rem] items-center justify-center rounded-full bg-status-bad-fg px-1 text-label-md font-medium leading-[1.125rem] text-card-on-accent"
      data-testid="badge"
      aria-hidden="true"
    >
      {{ badgeText(unread) }}
    </span>
  </RouterLink>
</template>
