<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { searchValues, type ValueOption } from '../data/reports'

// The Project and Link filters of a report: a server search, one page at a time (the Desk filter's own search under
// the user's permissions). `Load more` asks the next page. A change of report or company empties the field.
const value = defineModel<string>({ required: true })
const props = defineProps<{ report: string; fieldname: string; company: string; label: string }>()

const text = ref('')
// the text of the search the list on screen answers: "Load more" pages THAT search, never the label of a picked value
let query = ''
const options = ref<ValueOption[]>([])
const more = ref(false)
const open = ref(false)
const failed = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let ask = 0

async function fetchPage(next: string, start: number) {
  const id = ++ask
  if (!start) query = next
  try {
    const found = await searchValues(props.report, props.fieldname, next, props.company, start)
    if (id !== ask) return
    options.value = start ? [...options.value, ...found.rows] : found.rows
    more.value = found.more
    failed.value = false
  } catch {
    if (id !== ask) return
    options.value = []
    more.value = false
    failed.value = true
  }
}

function typed(next: string) {
  text.value = next
  value.value = ''
  open.value = true
  clearTimeout(timer)
  timer = setTimeout(() => fetchPage(next, 0), 250)
}

// focusing the field opens the list; it never clears a value that was picked
function opened() {
  open.value = true
  clearTimeout(timer)
  timer = setTimeout(() => fetchPage(value.value ? '' : text.value, 0), 250)
}

function pick(option: ValueOption) {
  value.value = option.value
  text.value = option.label
  open.value = false
}

function clear() {
  value.value = ''
  text.value = ''
  open.value = false
}

watch(
  () => [props.report, props.company],
  () => {
    text.value = ''
    value.value = ''
    options.value = []
    more.value = false
    open.value = false
  },
)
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
      :data-testid="'filter-' + fieldname"
      @focus="opened"
      @update:model-value="typed($event as string)"
    />
    <ul
      v-if="open"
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
          <span
            v-if="o.description && o.description !== o.label"
            class="block text-sm text-ink-gray-5"
          >
            {{ o.description }}
          </span>
        </button>
      </li>
      <li v-if="more">
        <button
          type="button"
          class="min-h-11 w-full px-3 text-start text-sm text-card-accent-strong"
          @click="fetchPage(query, options.length)"
        >
          {{ __('Load more', [], 'Card Mobile') }}
        </button>
      </li>
      <li v-if="value">
        <button
          type="button"
          class="min-h-11 w-full px-3 text-start text-sm text-ink-gray-5"
          @click="clear"
        >
          {{ __('Clear', [], 'Card Mobile') }}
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
