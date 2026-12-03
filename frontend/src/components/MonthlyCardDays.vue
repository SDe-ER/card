<script setup lang="ts">
import { computed, ref } from 'vue'
import { FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { isFriday, type DayRow, type StopReason } from '../data/monthlyCards'

// The days of a monthly card: a table on a wide screen, a list of rows on a phone (the same inputs).
// The server recalculates every total and checks every rule on save; nothing here is a rule.
const days = defineModel<DayRow[]>({ required: true })
const props = defineProps<{
  editable: boolean
  statuses: string[]
  workStatus: string
  stopReasons: StopReason[] | null
}>()

const open = ref<Set<number>>(new Set())
const toggle = (i: number) => {
  const next = new Set(open.value)
  if (next.has(i)) next.delete(i)
  else next.add(i)
  open.value = next
}
const lang = () => (typeof document === 'undefined' ? 'en' : document.documentElement.lang || 'en')
const dayName = (date: string) =>
  new Date(`${date}T00:00:00`).toLocaleDateString(lang(), { weekday: 'short' })
const dayNum = (date: string) => Number(date.slice(8, 10))

const statusOptions = computed(() => props.statuses.map((s) => ({ label: __(s), value: s })))
const reasonOptions = computed(() => [
  { label: __('No stop reason', [], 'Card Mobile'), value: '' },
  ...(props.stopReasons ?? []).map((r) => ({ label: r.reason_name || r.name, value: r.name })),
])
const reasonLabel = (name: string | null | undefined) =>
  props.stopReasons?.find((r) => r.name === name)?.reason_name || name || ''
const working = (row: DayRow) => row.day_status === props.workStatus
const hasStop = (row: DayRow) => !!row.stop_reason || Number(row.stopped_hours) > 0

function setReason(row: DayRow, value: string) {
  row.stop_reason = value || null
  const reason = props.stopReasons?.find((r) => r.name === value)
  if (reason && !row.responsible_party_type && reason.default_responsible_party_type)
    row.responsible_party_type = reason.default_responsible_party_type
}
</script>

<template>
  <div class="card-surface" data-testid="days">
    <div
      class="hidden grid-cols-[5.5rem_11rem_7rem_7rem_1fr_1fr] gap-2 border-b border-card-line bg-card-section px-3 py-2 text-label-md font-medium text-ink-gray-6 lg:grid"
      aria-hidden="true"
    >
      <span>{{ __('Date', [], 'Card Mobile') }}</span>
      <span>{{ __('Day status', [], 'Card Mobile') }}</span>
      <span>{{ __('Hours', [], 'Card Mobile') }}</span>
      <span>{{ __('Stopped hours', [], 'Card Mobile') }}</span>
      <span>{{ __('Stop reason', [], 'Card Mobile') }}</span>
      <span>{{ __('Notes', [], 'Card Mobile') }}</span>
    </div>
    <ul class="divide-y divide-card-line">
      <li
        v-for="(row, i) in days"
        :key="row.name || row.operation_date"
        class="grid grid-cols-[3.25rem_1fr_6rem] items-center gap-2 px-3 py-2 lg:grid-cols-[5.5rem_11rem_7rem_7rem_1fr_1fr]"
        :class="isFriday(row.operation_date) ? 'bg-status-warn-bg' : ''"
        data-testid="day-row"
      >
        <p class="leading-tight">
          <span class="block font-medium tabular-nums">{{ dayNum(row.operation_date) }}</span>
          <span class="block text-label-md text-ink-gray-5">{{
            dayName(row.operation_date)
          }}</span>
        </p>
        <template v-if="editable">
          <FormControl
            v-model="row.day_status"
            type="select"
            :placeholder="__('Select', [], 'Card Mobile')"
            size="md"
            :options="statusOptions"
            :aria-label="__('Day status', [], 'Card Mobile')"
          />
          <FormControl
            v-model="row.working_hours"
            type="number"
            size="md"
            min="0"
            max="24"
            step="any"
            inputmode="decimal"
            :disabled="!working(row)"
            :aria-label="__('Hours', [], 'Card Mobile')"
            :data-testid="`hours-${i}`"
          />
        </template>
        <template v-else>
          <span>{{ __(row.day_status) }}</span>
          <span class="text-end tabular-nums">{{ row.working_hours || 0 }}</span>
        </template>

        <!-- stop details: collapsed on a phone, in the table on a wide screen -->
        <button
          v-if="editable || hasStop(row) || row.notes"
          type="button"
          class="press col-span-3 -mt-1 flex min-h-8 items-center gap-1 text-label-md text-card-accent-strong lg:hidden"
          :aria-expanded="open.has(i)"
          @click="toggle(i)"
        >
          <span
            :class="open.has(i) ? 'lucide-chevron-up' : 'lucide-chevron-down'"
            class="size-4"
            aria-hidden="true"
          />
          {{ __('Stop details', [], 'Card Mobile') }}
          <span v-if="hasStop(row)" class="ms-1 size-1.5 rounded-full bg-status-warn-fg" />
        </button>
        <div
          class="col-span-3 grid grid-cols-2 gap-2 lg:contents"
          :class="open.has(i) ? '' : 'hidden lg:contents'"
        >
          <template v-if="editable">
            <FormControl
              v-model="row.stopped_hours"
              type="number"
              size="md"
              min="0"
              max="24"
              step="any"
              inputmode="decimal"
              :label="__('Stopped hours', [], 'Card Mobile')"
              class="lg:[&>label]:sr-only"
            />
            <FormControl
              v-if="stopReasons"
              :model-value="row.stop_reason || ''"
              type="select"
              :placeholder="__('Select', [], 'Card Mobile')"
              size="md"
              :options="reasonOptions"
              :label="__('Stop reason', [], 'Card Mobile')"
              class="lg:[&>label]:sr-only"
              @update:model-value="setReason(row, $event as string)"
            />
            <span v-else class="self-end text-sm text-ink-gray-6" dir="auto">{{
              reasonLabel(row.stop_reason)
            }}</span>
            <FormControl
              v-model="row.notes"
              type="text"
              size="md"
              :label="__('Notes', [], 'Card Mobile')"
              class="col-span-2 lg:col-span-1 lg:[&>label]:sr-only"
            />
          </template>
          <template v-else>
            <span class="tabular-nums">{{ row.stopped_hours || '' }}</span>
            <span dir="auto">{{ reasonLabel(row.stop_reason) }}</span>
            <span class="col-span-2 lg:col-span-1" dir="auto">{{ row.notes }}</span>
          </template>
        </div>
      </li>
    </ul>
  </div>
</template>
