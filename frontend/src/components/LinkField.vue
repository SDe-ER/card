<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { searchLink, type DocType, type Option } from '../data/docs'

// A Link field with the server's link search of THAT field (card.mobile_docs.search_link): the target DocType comes
// from the field on the server, under the user's own read right. The user types, picks one of at most 20 options.
const value = defineModel<string | null | undefined>({ required: true })
const props = defineProps<{
  doctype: DocType
  fieldname: string
  label: string
  table?: string
  disabled?: boolean
}>()

const text = ref('')
const options = ref<Option[]>([])
const open = ref(false)
const failed = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let ask = 0

watch(
  value,
  (now) => {
    if (!open.value) text.value = now || ''
  },
  { immediate: true },
)

// typing: an emptied box clears the value, as an emptied Link field does in Desk
function typing(next: string) {
  if (!next.trim() && value.value) value.value = null
  search(next)
}

function search(next: string) {
  text.value = next
  open.value = true
  clearTimeout(timer)
  timer = setTimeout(async () => {
    const id = ++ask
    try {
      const found = await searchLink(props.doctype, props.fieldname, next, props.table)
      if (id === ask) {
        options.value = found
        failed.value = false
      }
    } catch {
      if (id === ask) {
        options.value = []
        failed.value = true
      }
    }
  }, 250)
}

function pick(option: Option) {
  value.value = option.value
  text.value = option.value
  open.value = false
}
// closing without a pick shows the stored value again, never a half-typed text
function close() {
  open.value = false
  text.value = value.value || ''
}
function clear() {
  value.value = null
  text.value = ''
  open.value = false
}
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="relative">
    <FormControl
      :model-value="text"
      type="text"
      size="md"
      autocomplete="off"
      :label="label"
      :disabled="disabled"
      @focus="search('')"
      @update:model-value="typing($event as string)"
    />
    <ul
      v-if="open && !disabled"
      class="absolute inset-x-0 top-full z-20 mt-1 max-h-56 overflow-auto rounded-card border border-card-line bg-card-surface shadow-md"
      role="listbox"
    >
      <li v-if="failed" class="p-3 text-sm text-status-bad-fg">
        {{ __('The search failed. Try again.', [], 'Card Mobile') }}
      </li>
      <li v-else-if="!options.length" class="p-3 text-sm text-ink-gray-5">
        {{ __('No results.', [], 'Card Mobile') }}
      </li>
      <li v-for="o in options" :key="o.value" role="option">
        <button
          type="button"
          class="press min-h-11 w-full px-3 text-start hover:bg-card-section"
          dir="auto"
          @click="pick(o)"
        >
          {{ o.label }}
          <span v-if="o.label !== o.value" class="text-label-md text-ink-gray-5">{{
            o.value
          }}</span>
        </button>
      </li>
      <li class="flex">
        <button
          type="button"
          class="min-h-11 flex-1 px-3 text-start text-sm text-status-bad-fg"
          @click="clear"
        >
          {{ __('Clear', [], 'Card Mobile') }}
        </button>
        <button
          type="button"
          class="min-h-11 flex-1 px-3 text-start text-sm text-ink-gray-5"
          @click="close"
        >
          {{ __('Close', [], 'Card Mobile') }}
        </button>
      </li>
    </ul>
  </div>
</template>
