<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { ErrorMessage } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import TopBar from '../components/TopBar.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { getPortal, type PortalContext } from '../data/needs'

const route = useRoute()
const portal = ref<PortalContext | null>(null)
const error = ref('')

getPortal()
  .then((p) => (portal.value = p))
  .catch((e: Error) => (error.value = e.message))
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
    <ErrorMessage :message="error" />
    <p
      v-if="portal && !portal.requests.length"
      class="rounded-card bg-card-section p-4 text-ink-gray-6"
    >
      {{ __('No requests yet.') }}
    </p>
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
