<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { getPortal, type PortalContext } from '../data/needs'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'

const route = useRoute()
const portal = ref<PortalContext | null>(null)
const error = ref('')
const kind = ref<StateKind>('error')

getPortal()
  .then((p) => (portal.value = p))
  .catch((e: unknown) => {
    error.value = errorText(e)
    kind.value = errorKind(e)
  })
const reload = () => window.location.reload()
</script>

<template>
  <TopBar :title="__('My requests')" />
  <div class="space-y-3 p-4">
    <p
      v-if="route.query.sent"
      class="rounded-control border border-status-ok-line bg-status-ok-bg p-3 text-status-ok-fg"
      role="status"
    >
      {{ __('Your request was sent to the supervisor.') }}
    </p>
    <SkeletonRows v-if="!portal && !error" />
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="reload" />
    <StateView
      v-else-if="portal && !portal.requests.length"
      kind="empty"
      :title="__('No requests yet.')"
    />
    <article
      v-for="(r, n) in portal?.requests ?? []"
      :key="r.name"
      class="rise space-y-2 card-surface p-4"
      :style="{ '--i': n }"
      data-testid="request"
    >
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <p class="truncate font-medium">{{ r.equipment_name }}</p>
          <p class="text-xs text-ink-gray-5">{{ r.name }} · {{ r.request_date }}</p>
        </div>
        <StatusBadge :status="r.review_status" />
      </div>
      <ul class="space-y-1 text-sm text-ink-gray-7">
        <li v-for="(line, i) in r.items" :key="i" class="flex justify-between gap-3">
          <span class="min-w-0 truncate">{{ line.description || line.item_code }}</span>
          <span class="shrink-0 tabular-nums">{{ line.qty }}</span>
        </li>
      </ul>
    </article>
  </div>
</template>
