<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { FormControl } from 'frappe-ui'
import { __ } from '../i18n'
import { searchParties, type PartyOption, type StatementKind } from '../data/statements'

// The party picker of the statements: a server search, one page at a time (the Desk link query of the report, so
// only a party with a card in a company the user may see is offered). `Load more` asks the next page.
const value = defineModel<string>({ required: true })
const props = defineProps<{ kind: StatementKind; company: string; label: string }>()

const text = ref('')
const options = ref<PartyOption[]>([])
const more = ref(false)
const open = ref(false)
const failed = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let ask = 0

async function fetchPage(next: string, start: number) {
  const id = ++ask
  try {
    const found = await searchParties(props.kind, next, props.company, start)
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

// focusing the field opens the list; it never clears a party that was picked
function opened() {
  open.value = true
  clearTimeout(timer)
  timer = setTimeout(() => fetchPage(value.value ? '' : text.value, 0), 250)
}

function pick(option: PartyOption) {
  value.value = option.value
  text.value = option.label
  open.value = false
}

// another kind or company is another list of parties
watch(
  () => [props.kind, props.company],
  () => {
    text.value = ''
    value.value = ''
    options.value = []
    more.value = false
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
      data-testid="party"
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
        </button>
      </li>
      <li v-if="more">
        <button
          type="button"
          class="min-h-11 w-full px-3 text-start text-sm text-card-accent-strong"
          data-testid="party-more"
          @click="fetchPage(text, options.length)"
        >
          {{ __('Load more', [], 'Card Mobile') }}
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
