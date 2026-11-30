<script setup lang="ts">
import { ref } from 'vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { __ } from '../i18n'
import {
  formatHours,
  getManagementContext,
  listMonthlyCards,
  type CardRow,
} from '../data/management'

const rows = ref<CardRow[] | null>(null)
const truncated = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const hoursLabel = (hours: number) => `${formatHours(hours)} ${__('Hours', [], 'Card Mobile')}`
// a role with no cards right (neither DocPerm nor the supervisor mobile grant): say so instead of an empty month
const available = ref(true)
getManagementContext()
  .then((c) => (available.value = c.cards))
  .catch(() => null)
listMonthlyCards()
  .then((r) => {
    rows.value = r.rows
    truncated.value = r.truncated
  })
  .catch((e: unknown) => {
    error.value = errorText(e)
    kind.value = errorKind(e)
  })
const reload = () => window.location.reload()
</script>

<template>
  <TopBar :title="__('Monthly cards', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="reload" />
    <p
      v-if="!available"
      class="rounded-card bg-card-section p-4 text-ink-gray-6"
      data-testid="no-cards-right"
    >
      {{ __('Monthly cards are not available for your role.', [], 'Card Mobile') }}
    </p>
    <SkeletonRows v-else-if="!rows && !error" />
    <StateView
      v-else-if="rows && !rows.length"
      kind="empty"
      :title="__('No monthly cards this month.', [], 'Card Mobile')"
    />
    <ul v-else-if="rows" class="divide-y divide-card-line card-surface" data-testid="cards">
      <li
        v-for="(row, i) in rows"
        :key="row.name"
        class="rise flex items-center justify-between gap-2 p-3"
        :style="{ '--i': i }"
      >
        <div class="min-w-0">
          <p class="truncate font-medium">{{ row.equipment_name || row.equipment }}</p>
          <p class="truncate text-sm text-ink-gray-5">
            {{ [row.project, hoursLabel(row.total_working_hours)].filter(Boolean).join(' · ') }}
          </p>
        </div>
        <StatusBadge
          :status="row.docstatus === 1 ? 'Submitted' : 'Draft'"
          data-testid="card-state"
        />
      </li>
    </ul>
    <p v-if="truncated" class="text-sm text-ink-gray-5" data-testid="truncated">
      {{ __('Only the first rows are shown.', [], 'Card Mobile') }}
    </p>
  </div>
</template>
