<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { getSessionContext } from '../data/session'
import { errorKind, type StateKind } from '../data/states'
import {
  formatAmount,
  getCardAccess,
  listCards,
  stateOf,
  today,
  type CardAccess,
  type CardListRow,
} from '../data/monthlyCards'
import { formatHours } from '../data/management'
import { __ } from '../i18n'

// The monthly cards the user may read, as Desk's list shows them: any month, any state, the same filters.
// The amount column exists only for a user who reads permlevel 1 (the server sends none to anyone else).
const router = useRouter()
const access = ref<CardAccess | null>(null)
const rows = ref<CardListRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const loading = ref(false)
// issue #367: the period close is offered to the roles that read Card Period Run in Desk
const periodRuns = ref(false)
const now = today()
const year = ref(String(now.year))
const month = ref(now.month)
const docstatus = ref('')
const txt = ref('')
let ask = 0

const monthName = (m: string) =>
  new Date(2000, Number(m) - 1, 1).toLocaleDateString(document.documentElement.lang || 'en', {
    month: 'long',
  })
const monthOptions = computed(() => [
  { label: __('All months', [], 'Card Mobile'), value: '' },
  ...(access.value?.options.month ?? [])
    .filter(Boolean)
    .map((m) => ({ label: monthName(m), value: m })),
])
const stateOptions = computed(() => [
  { label: __('Every state', [], 'Card Mobile'), value: '' },
  { label: __('Draft'), value: '0' },
  { label: __('Submitted'), value: '1' },
  { label: __('Cancelled'), value: '2' },
])

async function load(more = false) {
  const id = ++ask
  loading.value = true
  error.value = ''
  try {
    const result = await listCards({
      year: year.value,
      month: month.value,
      docstatus: docstatus.value,
      txt: txt.value,
      start: more ? rows.value?.length : 0,
      page_length: 20,
    })
    if (id !== ask) return
    rows.value = more ? [...(rows.value ?? []), ...result.rows] : result.rows
    hasMore.value = result.has_more
  } catch (e) {
    if (id !== ask) return
    error.value = errorText(e)
    kind.value = errorKind(e)
  } finally {
    if (id === ask) loading.value = false
  }
}

onMounted(async () => {
  getSessionContext()
    .then((ctx) => (periodRuns.value = !!ctx?.period_runs))
    .catch(() => null)
  try {
    access.value = await getCardAccess()
    // a role without the full editor keeps its own read-only screen
    if (access.value.mode === 'operator') return router.replace({ name: 'MyCards' })
    if (access.value.mode === 'review') return router.replace({ name: 'ManagementCards' })
    await load()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
})
const open = (name: string) => router.push({ name: 'MonthlyCardView', params: { name } })
const showMoney = computed(() => !!access.value?.view_money)
const hoursLabel = (h: number) => `${formatHours(h)} ${__('Hours', [], 'Card Mobile')}`
</script>

<template>
  <TopBar :title="__('Monthly cards', [], 'Card Mobile')" back>
    <Button
      v-if="periodRuns"
      variant="subtle"
      icon-left="lucide-calendar-check"
      :label="__('Period close', [], 'Card Mobile')"
      :route="{ name: 'PeriodRuns' }"
      data-testid="period-close"
    />
    <Button
      v-if="access?.create"
      variant="solid"
      theme="blue"
      icon-left="lucide-plus"
      :label="__('New card', [], 'Card Mobile')"
      :route="{ name: 'MonthlyCardNew' }"
      data-testid="new-card"
    />
  </TopBar>
  <div class="space-y-4 p-4">
    <form
      class="grid grid-cols-2 gap-2 lg:grid-cols-[8rem_12rem_12rem_1fr]"
      @submit.prevent="load()"
    >
      <FormControl v-model="year" type="number" size="md" :label="__('Year', [], 'Card Mobile')" />
      <FormControl
        v-model="month"
        type="select"
        size="md"
        :options="monthOptions"
        :label="__('Month', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <FormControl
        v-model="docstatus"
        type="select"
        size="md"
        :options="stateOptions"
        :label="__('State', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <FormControl
        v-model="txt"
        type="search"
        size="md"
        :label="__('Search', [], 'Card Mobile')"
        :placeholder="__('Card number or equipment', [], 'Card Mobile')"
      />
      <button type="submit" class="sr-only">{{ __('Search', [], 'Card Mobile') }}</button>
    </form>

    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!rows" />
    <StateView
      v-else-if="!rows.length"
      kind="empty"
      :title="__('No monthly cards for this period.', [], 'Card Mobile')"
    />
    <template v-else>
      <!-- phone: one row per card -->
      <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="cards">
        <li v-for="(row, i) in rows" :key="row.name" class="rise" :style="{ '--i': i }">
          <button
            type="button"
            class="press flex min-h-14 w-full items-center justify-between gap-2 p-3 text-start"
            @click="open(row.name)"
          >
            <span class="min-w-0">
              <span class="block truncate font-medium" dir="auto">{{
                row.equipment_name || row.equipment
              }}</span>
              <span class="block truncate text-sm text-ink-gray-5">
                {{
                  [row.name, row.project, hoursLabel(row.total_working_hours)]
                    .filter(Boolean)
                    .join(' · ')
                }}
              </span>
              <span
                v-if="showMoney && row.net_amount !== undefined"
                class="block text-sm tabular-nums"
              >
                {{ formatAmount(row.net_amount) }}
              </span>
            </span>
            <StatusBadge :status="stateOf(row.docstatus)" />
          </button>
        </li>
      </ul>
      <!-- wide screen: a table like Desk's list -->
      <div class="hidden overflow-x-auto card-surface lg:block">
        <table class="w-full text-start text-body-md" data-testid="cards-table">
          <thead class="bg-card-section text-label-md text-ink-gray-6">
            <tr>
              <th class="p-3 text-start">{{ __('Card number', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Equipment', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Project', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Period', [], 'Card Mobile') }}</th>
              <th class="p-3 text-end">{{ __('Hours', [], 'Card Mobile') }}</th>
              <th v-if="showMoney" class="p-3 text-end">
                {{ __('Net amount', [], 'Card Mobile') }}
              </th>
              <th class="p-3 text-start">{{ __('State', [], 'Card Mobile') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-card-line">
            <tr
              v-for="row in rows"
              :key="row.name"
              class="cursor-pointer hover:bg-card-section"
              tabindex="0"
              @click="open(row.name)"
              @keydown.enter="open(row.name)"
            >
              <td class="p-3 font-medium">{{ row.name }}</td>
              <td class="p-3" dir="auto">{{ row.equipment_name || row.equipment }}</td>
              <td class="p-3" dir="auto">{{ row.project }}</td>
              <td class="p-3 tabular-nums">{{ row.year }}-{{ row.month }}</td>
              <td class="p-3 text-end tabular-nums">{{ formatHours(row.total_working_hours) }}</td>
              <td v-if="showMoney" class="p-3 text-end tabular-nums">
                {{ formatAmount(row.net_amount) }}
              </td>
              <td class="p-3"><StatusBadge :status="stateOf(row.docstatus)" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <Button
        v-if="hasMore"
        variant="subtle"
        class="h-11 w-full"
        :loading="loading"
        :label="__('Show more', [], 'Card Mobile')"
        @click="load(true)"
      />
    </template>
  </div>
</template>
