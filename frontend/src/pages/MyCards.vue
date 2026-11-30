<script setup lang="ts">
import { ref } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { latestOnly } from '../data/management'
import {
  cardState,
  formatHours,
  listMyCards,
  monthName,
  pageLang,
  yearChoices,
  type MyCardPage,
  type MyCardRow,
} from '../data/myCards'
import { __ } from '../i18n'

// Issue #359: the operator's own monthly cards, hours only. The year defaults to the current one; a
// month narrows it. The server pages the list and refuses every card that is not his own.
const thisYear = new Date().getFullYear()
const year = ref(thisYear)
const month = ref<number | undefined>(undefined)
const rows = ref<MyCardRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const loadingMore = ref(false)
const lang = pageLang()
const months = Array.from({ length: 12 }, (_, i) => i + 1)
const hoursLabel = (hours: number) => __('{0} hours', [formatHours(hours)], 'Card Mobile')

const load = latestOnly((arg: { year: number; month?: number }) => listMyCards(arg), {
  start: () => {
    error.value = ''
    rows.value = null
    hasMore.value = false
    loadingMore.value = false
  },
  ok: (page: MyCardPage) => {
    rows.value = page.rows
    hasMore.value = page.has_more
  },
  fail: (message) => (error.value = message),
})
// every (re)load starts a new generation: a Show more answer that was asked in an older one is dropped
let generation = 0
const reload = () => {
  generation++
  return load({ year: year.value, month: month.value })
}

function pickYear(next: number) {
  year.value = next
  reload()
}
function pickMonth(next: number | undefined) {
  month.value = next
  reload()
}
async function more() {
  if (!rows.value) return
  const mine = generation
  loadingMore.value = true
  try {
    const page = await listMyCards({
      year: year.value,
      month: month.value,
      start: rows.value.length,
    })
    if (mine !== generation || !rows.value) return
    rows.value = [...rows.value, ...page.rows]
    hasMore.value = page.has_more
  } catch (e) {
    if (mine === generation) error.value = errorText(e)
  } finally {
    if (mine === generation) loadingMore.value = false
  }
}
reload()
</script>

<template>
  <TopBar :title="__('My monthly cards', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <div
      class="flex gap-2"
      role="group"
      :aria-label="__('Year', [], 'Card Mobile')"
      data-testid="years"
    >
      <Button
        v-for="y in yearChoices(thisYear)"
        :key="y"
        class="min-h-11 flex-1"
        :variant="year === y ? 'solid' : 'subtle'"
        :theme="year === y ? 'blue' : 'gray'"
        :label="String(y)"
        :aria-pressed="year === y"
        :data-year="y"
        @click="pickYear(y)"
      />
    </div>
    <div
      class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1"
      role="group"
      :aria-label="__('Month', [], 'Card Mobile')"
      data-testid="months"
    >
      <Button
        class="min-h-11 shrink-0"
        :variant="month === undefined ? 'solid' : 'subtle'"
        :theme="month === undefined ? 'blue' : 'gray'"
        :label="__('All months', [], 'Card Mobile')"
        :aria-pressed="month === undefined"
        data-month="all"
        @click="pickMonth(undefined)"
      />
      <Button
        v-for="m in months"
        :key="m"
        class="min-h-11 shrink-0"
        :variant="month === m ? 'solid' : 'subtle'"
        :theme="month === m ? 'blue' : 'gray'"
        :label="monthName(m, lang)"
        :aria-pressed="month === m"
        :data-month="m"
        @click="pickMonth(m)"
      />
    </div>

    <ErrorMessage :message="error" data-testid="error" />
    <Button
      v-if="error"
      class="w-full"
      :label="__('Try again', [], 'Card Mobile')"
      @click="reload"
    />
    <SkeletonRows v-if="!rows && !error" />
    <p
      v-else-if="rows && !rows.length"
      class="rounded-card bg-card-section p-4 text-ink-gray-6"
      data-testid="empty"
    >
      {{ __('No monthly cards for this period.', [], 'Card Mobile') }}
    </p>
    <ul v-else-if="rows" class="space-y-3" data-testid="my-cards">
      <li v-for="(row, i) in rows" :key="row.name">
        <RouterLink
          :to="{ name: 'MyCardView', params: { name: row.name } }"
          class="press rise flex min-h-[3.5rem] items-center justify-between gap-3 card-surface p-4"
          :style="{ '--i': i }"
          data-testid="my-card"
        >
          <div class="min-w-0">
            <p class="truncate font-medium">{{ row.equipment_name || row.equipment }}</p>
            <!-- each part in its own <bdi>, so the number stays next to its unit in a right-to-left line -->
            <p class="truncate text-sm text-ink-gray-5">
              <template
                v-for="(part, n) in [
                  monthName(row.month, lang) + ' ' + row.year,
                  row.project,
                  hoursLabel(row.total_working_hours),
                ].filter(Boolean)"
                :key="n"
              >
                <span v-if="n"> · </span><bdi>{{ part }}</bdi>
              </template>
            </p>
          </div>
          <span class="flex shrink-0 items-center gap-2">
            <StatusBadge :status="cardState(row)" data-testid="card-state" />
            <span
              class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
              aria-hidden="true"
            />
          </span>
        </RouterLink>
      </li>
    </ul>
    <Button
      v-if="hasMore"
      class="min-h-11 w-full"
      variant="subtle"
      :loading="loadingMore"
      :label="__('Show more', [], 'Card Mobile')"
      data-testid="more"
      @click="more"
    />
  </div>
</template>
