<script setup lang="ts">
import { ref } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { listMaintenanceMachines, type MaintenanceMachine } from '../data/maintenance'

// Issue #362: the machines whose maintenance the user may open. An operator gets his own machines; a
// supervisor or manager gets the fleet of the permitted companies (the server decides).
const rows = ref<MaintenanceMachine[] | null>(null)
const truncated = ref(false)
const error = ref('')

async function load() {
  error.value = ''
  rows.value = null
  try {
    const answer = await listMaintenanceMachines()
    rows.value = answer.rows
    truncated.value = answer.truncated
  } catch (e) {
    error.value = errorText(e)
  }
}
load()
</script>

<template>
  <TopBar :title="__('Maintenance', [], 'Card Mobile')" back />
  <div class="space-y-3 p-4">
    <SkeletonRows v-if="!rows && !error" />
    <ErrorMessage :message="error" data-testid="error" />
    <Button
      v-if="error"
      class="w-full"
      :label="__('Try again', [], 'Card Mobile')"
      @click="load"
    />
    <p v-if="rows && !rows.length" class="rounded-card bg-card-section p-4 text-ink-gray-6">
      {{ __('No equipment found.', [], 'Card Mobile') }}
    </p>
    <RouterLink
      v-for="(row, i) in rows ?? []"
      :key="row.name"
      :to="{ name: 'EquipmentMaintenance', params: { equipment: row.name } }"
      class="press rise flex min-h-[3.5rem] items-center justify-between gap-3 card-surface p-4"
      :style="{ '--i': i }"
      data-testid="machine"
    >
      <div class="min-w-0">
        <p class="truncate font-medium">{{ row.equipment_name || row.name }}</p>
        <p class="text-sm text-ink-gray-5">
          <bdi class="whitespace-nowrap">{{ row.name }}</bdi>
        </p>
      </div>
      <span class="flex shrink-0 items-center gap-2">
        <span
          v-if="row.open_reports"
          class="rounded-full bg-status-warn-bg px-2 text-sm tabular-nums text-status-warn-fg"
          data-testid="open-count"
        >
          {{ __('{0} open', [row.open_reports], 'Card Mobile') }}
        </span>
        <span
          class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
          aria-hidden="true"
        />
      </span>
    </RouterLink>
    <p v-if="truncated" class="text-sm text-ink-gray-5" data-testid="truncated">
      {{ __('Only the first rows are shown.', [], 'Card Mobile') }}
    </p>
  </div>
</template>
