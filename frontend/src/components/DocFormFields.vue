<script setup lang="ts">
import DocTable from './DocTable.vue'
import FieldInput from './FieldInput.vue'
import { type DocForm, type DocValues, type RowValues } from '../data/docs'

// The sections of a DocType form as the server described them for this user (see card/mobile_docs.py). `editable`
// says the record can be edited at all; each field still says whether the user's roles write it.
const doc = defineModel<DocValues>({ required: true })
defineProps<{ form: DocForm; editable: boolean }>()
</script>

<template>
  <div class="space-y-5" data-testid="doc-fields">
    <section
      v-for="(section, i) in form.sections"
      :key="i"
      class="space-y-3"
      :data-section="section.label"
    >
      <h2 v-if="section.label" class="text-headline-sm font-semibold">{{ section.label }}</h2>
      <div class="grid grid-cols-2 gap-x-3 gap-y-3 lg:grid-cols-4">
        <template v-for="field in section.fields" :key="field.fieldname">
          <div
            v-if="field.fieldtype !== 'Table'"
            :class="
              ['Small Text', 'Text'].includes(field.fieldtype) ? 'col-span-2 lg:col-span-4' : ''
            "
          >
            <FieldInput
              v-model="doc[field.fieldname]"
              :field="field"
              :doctype="form.doctype"
              :editable="editable"
            />
          </div>
          <div v-else class="col-span-2 lg:col-span-4">
            <DocTable
              v-model="doc[field.fieldname] as RowValues[]"
              :field="field"
              :doctype="form.doctype"
              :editable="editable"
            />
          </div>
        </template>
      </div>
    </section>
  </div>
</template>
