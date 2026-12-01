<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import NextServiceCard from '../components/NextServiceCard.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import {
  getMaintenanceSummary,
  listMaintenance,
  TYPES,
  type MaintenanceRow,
  type MaintenanceSummary,
  type MaintenanceType,
} from '../data/maintenance'
import { formatHours } from '../data/management'
import { ownParam } from '../data/routeGuard'

// Issue #362: the maintenance tab of one machine: the next service with its warning state, the report
// history (preventive and corrective, newest first, paged on the server) and the action to report a problem.
const route = useRoute()
const summary = ref<MaintenanceSummary | null>(null)
const rows = ref<MaintenanceRow[] | null>(null)
const hasMore = ref(false)
const type = ref<MaintenanceType | ''>('')
const error = ref('')
const loadingMore = ref(false)
let asked = 0

const equipment = () => ownParam(route, 'EquipmentMaintenance', 'equipment')
const options: (MaintenanceType | '')[] = ['', ...TYPES]

async function load() {
  const name = equipment()
  if (!name) return
  const mine = ++asked
  error.value = ''
  summary.value = null
  rows.value = null
  try {
    const [head, page] = await Promise.all([
      getMaintenanceSummary(name),
      listMaintenance(name, { type: type.value }),
    ])
    if (mine !== asked) return
    summary.value = head
    rows.value = page.rows
    hasMore.value = page.has_more
  } catch (e) {
    if (mine === asked) error.value = errorText(e)
  }
}

async function pickType(next: MaintenanceType | '') {
  type.value = next
  const name = equipment()
  if (!name) return
  const mine = ++asked
  error.value = ''
  rows.value = null
  try {
    const page = await listMaintenance(name, { type: next })
    if (mine !== asked) return
    rows.value = page.rows
    hasMore.value = page.has_more
  } catch (e) {
    if (mine === asked) error.value = errorText(e)
  }
}

async function more() {
  const name = equipment()
  if (!name || !rows.value) return
  const mine = asked
  loadingMore.value = true
  try {
    const page = await listMaintenance(name, { type: type.value, start: rows.value.length })
    if (mine !== asked || !rows.value) return
    const seen = new Set(rows.value.map((row) => row.name))
    rows.value = [...rows.value, ...page.rows.filter((row) => !seen.has(row.name))]
    hasMore.value = page.has_more
  } catch (e) {
    if (mine === asked) error.value = errorText(e)
  } finally {
    loadingMore.value = false
  }
}

watch(equipment, (name, previous) => name && name !== previous && load(), { immediate: true })
</script>

<template>
  <TopBar :title="summary?.equipment_name || __('Maintenance', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <ErrorMessage :message="error" data-testid="error" />
    <Button
      v-if="error"
      class="w-full"
      :label="__('Try again', [], 'Card Mobile')"
      @click="load"
    />
    <SkeletonRows v-if="!summary && !error" />

    <template v-if="summary">
      <NextServiceCard :block="summary.next_service" />

      <Button
        v-if="summary.can.report"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        icon-left="lucide-circle-plus"
        :label="__('Report a problem', [], 'Card Mobile')"
        :route="{ name: 'MaintenanceReportNew', params: { equipment: summary.equipment } }"
        data-testid="report"
      />

      <div class="flex flex-wrap gap-2" data-testid="type-filter">
        <button
          v-for="option in options"
          :key="option"
          type="button"
          class="min-h-11 rounded-full border border-card-line bg-card-surface px-4 text-body-md"
          :class="
            type === option
              ? '!border-card-accent-strong bg-status-info-bg font-medium text-status-info-fg'
              : ''
          "
          :data-type="option"
          @click="pickType(option)"
        >
          {{ option ? __(option, [], 'Card Mobile') : __('All', [], 'Card Mobile') }}
        </button>
      </div>
    </template>

    <SkeletonRows v-if="summary && !rows && !error" />
    <p
      v-if="rows && !rows.length"
      class="rounded-card bg-card-section p-4 text-ink-gray-6"
      data-testid="empty"
    >
      {{ __('No maintenance reports yet.', [], 'Card Mobile') }}
    </p>
    <RouterLink
      v-for="(row, i) in rows ?? []"
      :key="row.name"
      :to="{ name: 'MaintenanceView', params: { name: row.name } }"
      class="press rise block space-y-1 card-surface p-4"
      :style="{ '--i': Math.min(i, 8) }"
      data-testid="record"
    >
      <div class="flex items-center justify-between gap-2">
        <p class="font-medium">{{ __(row.maintenance_type, [], 'Card Mobile') }}</p>
        <StatusBadge :status="row.status" />
      </div>
      <p class="line-clamp-2 text-sm text-ink-gray-6">{{ row.description }}</p>
      <p class="text-xs text-ink-gray-5">
        <bdi dir="ltr" class="tabular-nums">{{ row.reported_on?.slice(0, 10) }}</bdi>
        <template v-if="row.hours_at_report">
          ·
          <bdi class="whitespace-nowrap tabular-nums">
            {{ __('{0} h', [formatHours(row.hours_at_report)], 'Card Mobile') }}
          </bdi>
        </template>
        <template v-if="row.machine_stopped">
          · {{ __('Machine stopped', [], 'Card Mobile') }}
        </template>
      </p>
    </RouterLink>
    <Button
      v-if="hasMore"
      class="w-full"
      :loading="loadingMore"
      :label="__('Show more', [], 'Card Mobile')"
      data-testid="more"
      @click="more"
    />
  </div>
</template>
