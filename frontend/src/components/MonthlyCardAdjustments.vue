<script setup lang="ts">
import { computed } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { formatAmount, type AdjustmentRow } from '../data/monthlyCards'

// The additions and deductions of a monthly card. The amount column exists only for a user whose roles
// read permlevel 1 (the server sends no amount to anyone else); writing one needs write on that level.
const rows = defineModel<AdjustmentRow[]>({ required: true })
const props = defineProps<{
  editable: boolean
  types: string[]
  sides: string[]
  typeNames: string[]
  showMoney: boolean
  writeMoney: boolean
  periodStart: string
  periodEnd: string
}>()

const typeOptions = computed(() => props.types.map((t) => ({ label: __(t), value: t })))
const sideOptions = computed(() =>
  props.sides.map((s) => ({ label: s ? __(s) : __('Card side', [], 'Card Mobile'), value: s })),
)
const refOptions = computed(() => [
  { label: '', value: '' },
  ...props.typeNames.map((n) => ({ label: n, value: n })),
])

function add() {
  const now = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  const today = `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`
  const date =
    today < props.periodStart
      ? props.periodStart
      : today > props.periodEnd
        ? props.periodEnd
        : today
  rows.value = [
    ...rows.value,
    {
      adjustment_date: date,
      adjustment_type: props.types[0] ?? '',
      description: '',
      amount: props.writeMoney ? 0 : undefined,
    },
  ]
}
const remove = (i: number) => (rows.value = rows.value.filter((_, at) => at !== i))
</script>

<template>
  <div class="space-y-2" data-testid="adjustments">
    <p v-if="!rows.length && !editable" class="rounded-card bg-card-section p-3 text-ink-gray-6">
      {{ __('No additions or deductions.', [], 'Card Mobile') }}
    </p>
    <section
      v-for="(row, i) in rows"
      :key="row.name || i"
      class="space-y-2 card-surface p-3"
      data-testid="adjustment-row"
    >
      <template v-if="editable && !row.is_cash_disbursement">
        <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
          <FormControl
            v-model="row.adjustment_type"
            type="select"
            :placeholder="__('Select', [], 'Card Mobile')"
            size="md"
            :options="typeOptions"
            :label="__('Type', [], 'Card Mobile')"
          />
          <FormControl
            v-model="row.adjustment_date"
            type="date"
            :placeholder="__('Select date', [], 'Card Mobile')"
            size="md"
            :label="__('Date', [], 'Card Mobile')"
          />
          <FormControl
            v-if="showMoney"
            v-model="row.amount"
            type="number"
            size="md"
            step="any"
            inputmode="decimal"
            :disabled="!writeMoney"
            :label="__('Amount', [], 'Card Mobile')"
          />
          <FormControl
            v-model="row.side"
            type="select"
            :placeholder="__('Select', [], 'Card Mobile')"
            size="md"
            :options="sideOptions"
            :label="__('Card side', [], 'Card Mobile')"
          />
        </div>
        <div class="grid grid-cols-1 gap-2 lg:grid-cols-2">
          <FormControl
            v-model="row.description"
            type="text"
            size="md"
            :label="__('Description', [], 'Card Mobile')"
          />
          <FormControl
            v-if="typeNames.length"
            :model-value="row.adjustment_type_ref || ''"
            type="select"
            :placeholder="__('Select', [], 'Card Mobile')"
            size="md"
            :options="refOptions"
            :label="__('Adjustment type', [], 'Card Mobile')"
            @update:model-value="row.adjustment_type_ref = ($event as string) || null"
          />
        </div>
        <Button
          variant="ghost"
          theme="red"
          icon-left="lucide-trash-2"
          :label="__('Remove', [], 'Card Mobile')"
          @click="remove(i)"
        />
      </template>
      <template v-else>
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <p class="font-medium" dir="auto">{{ row.description }}</p>
            <p class="text-sm text-ink-gray-5">
              {{ __(row.adjustment_type) }} · {{ row.adjustment_date }}
              <span v-if="row.side"> · {{ __(row.side) }}</span>
            </p>
            <p v-if="row.is_cash_disbursement" class="text-sm text-status-warn-fg">
              {{ __('Cash payment', [], 'Card Mobile') }}: {{ row.cash_status || '' }}
            </p>
          </div>
          <span
            v-if="showMoney"
            class="shrink-0 font-medium tabular-nums"
            data-testid="adjustment-amount"
          >
            {{ formatAmount(row.amount) }}
          </span>
        </div>
      </template>
    </section>
    <Button
      v-if="editable && writeMoney"
      variant="subtle"
      icon-left="lucide-plus"
      :label="__('Add a row', [], 'Card Mobile')"
      class="h-11 w-full"
      data-testid="add-adjustment"
      @click="add"
    />
  </div>
</template>
