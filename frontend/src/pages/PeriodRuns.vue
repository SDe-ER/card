<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { formatAmount } from '../data/monthlyCards'
import {
  getRunAccess,
  lastMonth,
  listRuns,
  MONTHS,
  prepareRun,
  runState,
  type RunAccess,
  type RunListRow,
} from '../data/periodRuns'
import { errorKind, type StateKind } from '../data/states'
import { __ } from '../i18n'

// The period runs the user may read, as Desk's list shows them, and the Desk "New period run" (prepare): the draft run
// of a company-month. The totals appear only for a role that reads permlevel 1 (the server sends none to anyone else).
const router = useRouter()
const access = ref<RunAccess | null>(null)
const rows = ref<RunListRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const loading = ref(false)
const problem = ref('')
const busy = ref(false)
const year = ref('')
const month = ref('')
const docstatus = ref('')
const prep = ref({ company: '', month: lastMonth().month, year: String(lastMonth().year) })
let ask = 0

const monthName = (m: string) =>
  new Date(2000, Number(m) - 1, 1).toLocaleDateString(document.documentElement.lang || 'en', {
    month: 'long',
  })
const monthOptions = (all: boolean) => [
  ...(all ? [{ label: __('All months', [], 'Card Mobile'), value: '' }] : []),
  ...MONTHS.map((m) => ({ label: monthName(m), value: m })),
]
const stateOptions = computed(() => [
  { label: __('Every state', [], 'Card Mobile'), value: '' },
  { label: __('Draft'), value: '0' },
  { label: __('Submitted'), value: '1' },
  { label: __('Cancelled'), value: '2' },
])
const showMoney = computed(() => !!access.value?.view_money)

async function load(more = false) {
  const id = ++ask
  loading.value = true
  error.value = ''
  try {
    const result = await listRuns({
      year: year.value,
      month: month.value,
      docstatus: docstatus.value,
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
  try {
    access.value = await getRunAccess()
    prep.value.company = access.value.companies[0] ?? ''
    await load()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
})

const open = (name: string) => router.push({ name: 'PeriodRunView', params: { name } })

async function prepare() {
  busy.value = true
  problem.value = ''
  try {
    const result = await prepareRun(prep.value.company, prep.value.month, prep.value.year)
    await router.push({ name: 'PeriodRunView', params: { name: result.name } })
  } catch (e) {
    problem.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <TopBar :title="__('Period close', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <section
      v-if="access?.prepare"
      class="space-y-2 card-surface p-3"
      data-testid="prepare"
      :aria-label="__('Prepare a period run', [], 'Card Mobile')"
    >
      <h2 class="text-headline-sm font-semibold">
        {{ __('Prepare a period run', [], 'Card Mobile') }}
      </h2>
      <div class="grid grid-cols-2 gap-2 lg:grid-cols-[1fr_12rem_8rem_auto]">
        <FormControl
          v-model="prep.company"
          type="select"
          size="md"
          class="col-span-2 lg:col-span-1"
          :options="access.companies"
          :label="__('Company', [], 'Card Mobile')"
        />
        <FormControl
          v-model="prep.month"
          type="select"
          size="md"
          :options="monthOptions(false)"
          :label="__('Month', [], 'Card Mobile')"
        />
        <FormControl
          v-model="prep.year"
          type="number"
          size="md"
          :label="__('Year', [], 'Card Mobile')"
        />
        <Button
          variant="solid"
          theme="blue"
          class="col-span-2 h-10 self-end lg:col-span-1"
          :loading="busy"
          :disabled="!prep.company"
          :label="__('Prepare', [], 'Card Mobile')"
          data-testid="prepare-go"
          @click="prepare"
        />
      </div>
      <p
        v-if="problem"
        class="rounded-card border border-status-bad-line bg-status-bad-bg p-3 text-sm text-status-bad-fg"
        role="alert"
        data-testid="problem"
      >
        {{ problem }}
      </p>
    </section>

    <form class="grid grid-cols-2 gap-2 lg:grid-cols-[8rem_12rem_12rem]" @submit.prevent="load()">
      <FormControl v-model="year" type="number" size="md" :label="__('Year', [], 'Card Mobile')" />
      <FormControl
        v-model="month"
        type="select"
        size="md"
        :options="monthOptions(true)"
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
      <button type="submit" class="sr-only">{{ __('Search', [], 'Card Mobile') }}</button>
    </form>

    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!rows" />
    <StateView
      v-else-if="!rows.length"
      kind="empty"
      :title="__('No period runs for this period.', [], 'Card Mobile')"
    />
    <template v-else>
      <!-- phone: one row per run -->
      <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="runs">
        <li v-for="(row, i) in rows" :key="row.name" class="rise" :style="{ '--i': i }">
          <button
            type="button"
            class="press flex min-h-14 w-full items-center justify-between gap-2 p-3 text-start"
            @click="open(row.name)"
          >
            <span class="min-w-0">
              <span class="block truncate font-medium" dir="auto">
                {{ monthName(row.month) }} {{ row.year }} · v{{ row.version }}
              </span>
              <span class="block truncate text-sm text-ink-gray-5" dir="auto">
                {{ [row.name, row.company].join(' · ') }}
              </span>
              <span
                v-if="showMoney && row.supplier_total !== undefined"
                class="block text-sm tabular-nums"
              >
                {{ formatAmount(row.supplier_total) }} / {{ formatAmount(row.customer_total) }}
              </span>
            </span>
            <StatusBadge :status="runState(row)" />
          </button>
        </li>
      </ul>
      <!-- wide screen: a table like Desk's list -->
      <div class="hidden overflow-x-auto card-surface lg:block">
        <table class="w-full text-start text-body-md" data-testid="runs-table">
          <thead class="bg-card-section text-label-md text-ink-gray-6">
            <tr>
              <th class="p-3 text-start">{{ __('Period run', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Company', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Period', [], 'Card Mobile') }}</th>
              <th class="p-3 text-end">{{ __('Version', [], 'Card Mobile') }}</th>
              <th class="p-3 text-end">{{ __('Source documents', [], 'Card Mobile') }}</th>
              <th v-if="showMoney" class="p-3 text-end">
                {{ __('Supplier total', [], 'Card Mobile') }}
              </th>
              <th v-if="showMoney" class="p-3 text-end">
                {{ __('Customer total', [], 'Card Mobile') }}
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
              <td class="p-3" dir="auto">{{ row.company }}</td>
              <td class="p-3 tabular-nums">{{ row.year }}-{{ row.month }}</td>
              <td class="p-3 text-end tabular-nums">{{ row.version }}</td>
              <td class="p-3 text-end tabular-nums">{{ row.source_count }}</td>
              <td v-if="showMoney" class="p-3 text-end tabular-nums">
                {{ formatAmount(row.supplier_total) }}
              </td>
              <td v-if="showMoney" class="p-3 text-end tabular-nums">
                {{ formatAmount(row.customer_total) }}
              </td>
              <td class="p-3"><StatusBadge :status="runState(row)" /></td>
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
