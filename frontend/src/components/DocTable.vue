<script setup lang="ts">
import { Button } from 'frappe-ui'
import FieldInput from './FieldInput.vue'
import { __ } from '../i18n'
import { type DocType, type FieldMeta, type RowValues } from '../data/docs'

// A child table of a DocType: a table on a wide screen, one card per row on a phone (the same inputs). A row can be
// added or removed only when the user's roles write the table; the server checks every level again.
const rows = defineModel<RowValues[]>({ required: true })
const props = defineProps<{ field: FieldMeta; doctype: DocType; editable: boolean }>()

const canEdit = () => props.editable && props.field.write
const add = () => (rows.value = [...rows.value, {}])
const remove = (i: number) => (rows.value = rows.value.filter((_, at) => at !== i))
</script>

<template>
  <section class="space-y-2" :data-table="field.fieldname">
    <h3 class="text-sm font-medium text-ink-gray-6">{{ field.label }}</h3>
    <p v-if="!rows.length && !canEdit()" class="rounded-card bg-card-section p-3 text-ink-gray-6">
      {{ __('No rows.', [], 'Card Mobile') }}
    </p>
    <div v-if="rows.length" class="card-surface">
      <div
        class="hidden gap-2 border-b border-card-line bg-card-section px-3 py-2 text-label-md font-medium text-ink-gray-6 lg:grid"
        :style="{
          gridTemplateColumns: `repeat(${field.columns?.length ?? 1}, minmax(0, 1fr)) 3rem`,
        }"
        aria-hidden="true"
      >
        <span v-for="c in field.columns" :key="c.fieldname">{{ c.label }}</span>
        <span />
      </div>
      <ul class="divide-y divide-card-line">
        <li
          v-for="(row, i) in rows"
          :key="row.name || i"
          class="grid grid-cols-2 items-end gap-2 px-3 py-2 lg:items-center"
          :style="{ '--cols': (field.columns?.length ?? 1) + 1 }"
          :class="'lg:[grid-template-columns:repeat(var(--cols),minmax(0,1fr))]'"
          data-testid="table-row"
        >
          <FieldInput
            v-for="c in field.columns"
            :key="c.fieldname"
            v-model="row[c.fieldname]"
            :field="c"
            :doctype="doctype"
            :table="field.fieldname"
            :editable="canEdit()"
          />
          <Button
            v-if="canEdit()"
            variant="ghost"
            theme="red"
            icon="lucide-trash-2"
            class="size-11"
            :aria-label="__('Remove', [], 'Card Mobile')"
            @click="remove(i)"
          />
        </li>
      </ul>
    </div>
    <Button
      v-if="canEdit()"
      variant="subtle"
      icon-left="lucide-plus"
      class="h-11 w-full"
      :label="__('Add a row', [], 'Card Mobile')"
      @click="add"
    />
  </section>
</template>
