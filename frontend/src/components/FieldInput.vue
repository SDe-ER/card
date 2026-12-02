<script setup lang="ts">
import { computed } from 'vue'
import { FormControl } from 'frappe-ui'
import LinkField from './LinkField.vue'
import { __ } from '../i18n'
import { fromLocalInput, toLocalInput, type DocType, type FieldMeta } from '../data/docs'

// One field of a DocType, drawn from its meta: an input when the user may type into it, the value otherwise. The
// server decides what a user may read and write; a field it did not describe is never here.
const value = defineModel<unknown>({ required: true })
const props = defineProps<{
  field: FieldMeta
  doctype: DocType
  editable: boolean
  table?: string
  // a table cell: no label above, the column header says it
  compact?: boolean
}>()

const typable = computed(() => props.editable && props.field.write)
const selectOptions = computed(() =>
  ((props.field.options as string[]) ?? []).map((o) => ({ label: o ? __(o) : '', value: o })),
)
const formType = computed(() => {
  switch (props.field.fieldtype) {
    case 'Int':
    case 'Float':
    case 'Currency':
    case 'Percent':
      return 'number'
    case 'Date':
      return 'date'
    case 'Datetime':
      return 'datetime-local'
    case 'Small Text':
    case 'Text':
      return 'textarea'
    case 'Select':
      return 'select'
    case 'Check':
      return 'checkbox'
    default:
      return 'text'
  }
})
const shown = computed(() => {
  const v = value.value
  if (v === null || v === undefined || v === '') return '—'
  if (props.field.fieldtype === 'Check')
    return v ? __('Yes', [], 'Card Mobile') : __('No', [], 'Card Mobile')
  if (props.field.fieldtype === 'Select') return __(String(v))
  if (props.field.fieldtype === 'Currency')
    return new Intl.NumberFormat(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(Number(v))
  return String(v)
})
const label = computed(() => (props.compact ? '' : props.field.label))
// a Datetime is stored as "2026-12-01 10:30:00"; the browser's datetime-local input uses "2026-12-01T10:30"
const inputValue = computed(() =>
  props.field.fieldtype === 'Datetime' ? toLocalInput(value.value) : (value.value as string),
)
const setInput = (next: unknown) => {
  value.value = props.field.fieldtype === 'Datetime' ? fromLocalInput(String(next ?? '')) : next
}
</script>

<template>
  <LinkField
    v-if="typable && field.fieldtype === 'Link'"
    v-model="value as string | null"
    :doctype="doctype"
    :fieldname="field.fieldname"
    :table="table"
    :label="label || field.label"
  />
  <FormControl
    v-else-if="typable"
    :model-value="inputValue"
    @update:model-value="setInput"
    :type="formType"
    size="md"
    :label="label"
    :options="field.fieldtype === 'Select' ? selectOptions : undefined"
    :step="formType === 'number' ? 'any' : undefined"
    :inputmode="formType === 'number' ? 'decimal' : undefined"
    :placeholder="
      formType === 'select'
        ? __('Select', [], 'Card Mobile')
        : formType === 'date'
          ? __('Select date', [], 'Card Mobile')
          : undefined
    "
    :aria-label="field.label"
    :data-field="field.fieldname"
  />
  <div v-else class="min-w-0 text-sm" :data-field="field.fieldname">
    <p v-if="!compact" class="text-ink-gray-5">{{ field.label }}</p>
    <p
      class="break-words"
      dir="auto"
      :class="field.fieldtype === 'Currency' ? 'tabular-nums' : ''"
    >
      {{ shown }}
    </p>
  </div>
</template>
