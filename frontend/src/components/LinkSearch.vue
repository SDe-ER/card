<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { searchOptions, type Option } from '../data/monthlyCards'

// A link field with a server search (Desk's link search under the user's own permissions): the user types, the
// server answers at most 20 options, the user picks one. `label` is the text shown for the current value.
const value = defineModel<string | null | undefined>({ required: true })
const props = defineProps<{
  doctype: 'Card Equipment' | 'Employee'
  label: string
  shown?: string | null
  disabled?: boolean
}>()
const emit = defineEmits<{ picked: [option: Option] }>()

const text = ref('')
const options = ref<Option[]>([])
const open = ref(false)
const failed = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let ask = 0

watch(
  () => [props.shown, value.value],
  () => (text.value = props.shown || value.value || ''),
  { immediate: true },
)

function typed(next: string) {
  text.value = next
  open.value = true
  clearTimeout(timer)
  timer = setTimeout(async () => {
    const id = ++ask
    try {
      const found = await searchOptions(props.doctype, next)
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
  text.value = option.label
  open.value = false
  emit('picked', option)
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
      @focus="typed(text === (shown || value) ? '' : text)"
      @update:model-value="typed($event as string)"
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
      <li>
        <button
          type="button"
          class="min-h-11 w-full px-3 text-start text-sm text-ink-gray-5"
          @click="open = false"
        >
          {{ __('Close', [], 'Card Mobile') }}
        </button>
      </li>
    </ul>
  </div>
</template>
