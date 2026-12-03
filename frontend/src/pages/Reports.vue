<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, FormControl } from 'frappe-ui'
import FilterSearch from '../components/FilterSearch.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import {
  buildFilters,
  downloadCsv,
  getCatalog,
  getReport,
  initialValues,
  missingRequired,
  isSearch,
  messageLines,
  PAGE,
  shownCount,
  visibleColumns,
  type FormValues,
  type ReportCatalog,
  type ReportFilter,
  type ReportInfo,
  type ReportResult,
  type SelectOption,
} from '../data/reports'
import { formatCell, isNumeric, type StatementColumn } from '../data/statements'
import { __ } from '../i18n'

// The Card reports (issue #369): the Desk report and its Desk filters, read only. The server decides which reports
// the user may run and returns the rows; this page sends the filters and draws the answer.
const router = useRouter()
const catalog = ref<ReportCatalog | null>(null)
const picked = ref('')
const values = ref<FormValues>({})
const result = ref<ReportResult | null>(null)
const shown = ref<Record<string, unknown> | null>(null)
const page = ref(1)
const loading = ref(false)
const csvBusy = ref(false)
const error = ref('')
const csvError = ref('')
const moreError = ref('')
const errorState = ref<StateKind>('error')
let ask = 0

const locale = document.documentElement.lang || undefined
const info = computed<ReportInfo | null>(
  () => catalog.value?.reports.find((r) => r.name === picked.value) ?? null,
)
const reportOptions = computed(() =>
  (catalog.value?.reports ?? []).map((r) => ({ label: r.label, value: r.name })),
)
const companyOptions = computed(() =>
  (catalog.value?.companies ?? []).map((c) => ({ label: c, value: c })),
)
const company = computed(() => String(values.value.company ?? ''))
const missing = computed(() => (info.value ? missingRequired(info.value, values.value) : null))
const columns = computed(() => visibleColumns(result.value?.columns ?? []))
const count = computed(() => shownCount(page.value, result.value?.rows.length ?? 0))
const rows = computed(() => (result.value?.rows ?? []).slice(0, count.value))
// every row of the whole report is on the screen (the server pages the report in blocks)
const allShown = computed(() => count.value >= (result.value?.total ?? 0))
const nextCount = computed(() => Math.min(PAGE, (result.value?.total ?? 0) - count.value))
const loadingMore = ref(false)

onMounted(async () => {
  try {
    catalog.value = await getCatalog()
  } catch (e) {
    error.value = errorText(e)
    errorState.value = errorKind(e)
  }
})

function drop() {
  // an answer still on its way belongs to the old report or company: drop it
  ask++
  loading.value = false
  result.value = null
  shown.value = null
  page.value = 1
  error.value = ''
  csvError.value = ''
  moreError.value = ''
}

function choose(name: string) {
  picked.value = name
  drop()
  const next = catalog.value?.reports.find((r) => r.name === name)
  values.value = next ? initialValues(next, catalog.value?.company ?? null) : {}
}

async function run() {
  if (!info.value || missing.value) return
  const id = ++ask
  loading.value = true
  error.value = ''
  csvError.value = ''
  const filters = buildFilters(info.value, values.value)
  try {
    const answer = await getReport(info.value.name, filters)
    if (id !== ask) return
    result.value = answer
    shown.value = filters
    page.value = 1
  } catch (e) {
    if (id !== ask) return
    result.value = null
    error.value = errorText(e)
    errorState.value = errorKind(e)
  } finally {
    if (id === ask) loading.value = false
  }
}

// the next rows: on the screen already, or the next block from the server (the same filters as the first block)
async function showMore() {
  const current = result.value
  if (!current || !shown.value || loadingMore.value) return
  const wanted = (page.value + 1) * PAGE
  if (wanted > current.rows.length && current.more) {
    const id = ask
    loadingMore.value = true
    moreError.value = ''
    try {
      const next = await getReport(current.report, shown.value, current.rows.length)
      if (id !== ask || result.value !== current) return
      current.rows = [...current.rows, ...next.rows]
      current.more = next.more
      current.total = next.total
    } catch (e) {
      if (id === ask) moreError.value = errorText(e)
      return
    } finally {
      if (id === ask) loadingMore.value = false
    }
  }
  page.value++
}

async function csv() {
  if (!result.value || !shown.value) return
  csvBusy.value = true
  csvError.value = ''
  try {
    // the CSV of the filters the screen shows, not of a form edited after the run
    await downloadCsv(result.value.report, shown.value)
  } catch (e) {
    // the report stays on screen; only the CSV failed
    csvError.value = errorText(e)
  } finally {
    csvBusy.value = false
  }
}

const options = (f: ReportFilter) => (f.options as SelectOption[]).map((o) => ({ ...o }))
const cell = (row: Record<string, unknown>, c: StatementColumn) =>
  formatCell(row[c.fieldname], c, locale)
// the columns of a row after its first one that have a value (a phone shows only those)
const facts = (row: Record<string, unknown>) =>
  columns.value
    .slice(1)
    .map((c) => ({ c, text: cell(row, c) }))
    .filter((f) => f.text !== '')
const tileText = (value: unknown, datatype?: string) =>
  formatCell(value, { fieldname: 'v', label: '', fieldtype: datatype }, locale)
</script>

<template>
  <TopBar :title="__('Reports', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <StateView
      v-if="error && !catalog"
      :kind="errorState"
      :message="error"
      retry
      @retry="router.go(0)"
    />
    <SkeletonRows v-else-if="!catalog" />
    <template v-else>
      <FormControl
        :model-value="picked"
        type="select"
        size="md"
        :options="reportOptions"
        :placeholder="__('Choose a report', [], 'Card Mobile')"
        :label="__('Report', [], 'Card Mobile')"
        data-testid="report-picker"
        @update:model-value="choose($event as string)"
      />

      <form
        v-if="info"
        class="grid grid-cols-2 gap-2 lg:grid-cols-4"
        data-testid="filters"
        @submit.prevent="run"
      >
        <template v-for="f in info.filters" :key="info.name + f.fieldname">
          <FormControl
            v-if="f.fieldtype === 'Company'"
            v-model="values[f.fieldname]"
            type="select"
            size="md"
            class="col-span-2 lg:col-span-1"
            :options="companyOptions"
            :label="f.label"
            @update:model-value="drop"
          />
          <FilterSearch
            v-else-if="isSearch(f)"
            :model-value="String(values[f.fieldname] ?? '')"
            class="col-span-2 lg:col-span-1"
            :report="info.name"
            :fieldname="f.fieldname"
            :company="company"
            :label="f.label"
            @update:model-value="values[f.fieldname] = $event"
          />
          <FormControl
            v-else-if="f.fieldtype === 'Select'"
            v-model="values[f.fieldname]"
            type="select"
            size="md"
            :options="options(f)"
            :label="f.label"
          />
          <FormControl
            v-else-if="f.fieldtype === 'Date'"
            v-model="values[f.fieldname]"
            type="date"
            size="md"
            :label="f.label"
          />
          <FormControl
            v-else-if="f.fieldtype === 'Int' || f.fieldtype === 'Float'"
            v-model="values[f.fieldname]"
            type="number"
            size="md"
            :label="f.label"
          />
          <FormControl
            v-else
            v-model="values[f.fieldname]"
            type="checkbox"
            class="col-span-2"
            :label="f.label"
          />
        </template>
        <Button
          type="submit"
          variant="solid"
          theme="blue"
          class="col-span-2 h-12 lg:col-span-1"
          :disabled="!!missing"
          :loading="loading"
          icon-left="lucide-file-text"
          :label="__('Show report', [], 'Card Mobile')"
          data-testid="run"
        />
      </form>

      <StateView v-if="error" :kind="errorState" :message="error" retry @retry="run" />
      <SkeletonRows v-else-if="loading" />
      <template v-else-if="result">
        <div
          v-if="messageLines(result.message).length"
          class="space-y-1 rounded-card bg-card-section p-3 text-sm"
          dir="auto"
          data-testid="message"
        >
          <p v-for="(line, i) in messageLines(result.message)" :key="i">{{ line }}</p>
        </div>
        <ul v-if="result.summary.length" class="grid grid-cols-2 gap-2 lg:grid-cols-4">
          <li
            v-for="tile in result.summary"
            :key="tile.label"
            class="card-surface p-3"
            data-testid="summary"
          >
            <span class="block text-label-md text-ink-gray-5">{{ tile.label }}</span>
            <span class="block font-medium tabular-nums" dir="ltr">{{
              tileText(tile.value, tile.datatype)
            }}</span>
          </li>
        </ul>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="text-sm text-ink-gray-6" data-testid="count">
            {{ __('Showing {0} of {1} rows', [rows.length, result.total], 'Card Mobile') }}
          </p>
          <p v-if="csvError" class="grow text-sm text-status-bad-fg" data-testid="csv-error">
            {{ csvError }}
          </p>
          <Button
            v-if="info?.can_export"
            variant="subtle"
            icon-left="lucide-download"
            :label="csvError ? __('Try again', [], 'Card Mobile') : __('CSV', [], 'Card Mobile')"
            :loading="csvBusy"
            :disabled="!result.total"
            data-testid="csv"
            @click="csv"
          />
        </div>
        <StateView
          v-if="!result.rows.length"
          kind="empty"
          :title="__('No rows for these filters.', [], 'Card Mobile')"
        />
        <template v-else>
          <!-- phone: one block per row -->
          <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="rows">
            <li v-for="(row, i) in rows" :key="i" class="space-y-1 p-3">
              <p class="font-medium" dir="auto">{{ cell(row, columns[0]) }}</p>
              <dl class="grid grid-cols-2 gap-x-3 text-sm">
                <template v-for="f in facts(row)" :key="f.c.fieldname">
                  <dt class="text-ink-gray-5">{{ f.c.label }}</dt>
                  <dd
                    class="text-end"
                    :class="{ 'tabular-nums': isNumeric(f.c) }"
                    :dir="isNumeric(f.c) ? 'ltr' : 'auto'"
                  >
                    {{ f.text }}
                  </dd>
                </template>
              </dl>
            </li>
          </ul>
          <!-- wide screen: a table like the Desk report -->
          <div class="hidden overflow-x-auto card-surface lg:block">
            <table class="w-full text-body-md" data-testid="rows-table">
              <thead class="bg-card-section text-label-md text-ink-gray-6">
                <tr>
                  <th
                    v-for="c in columns"
                    :key="c.fieldname"
                    class="p-3"
                    :class="isNumeric(c) ? 'text-end' : 'text-start'"
                  >
                    {{ c.label }}
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-card-line">
                <tr v-for="(row, i) in rows" :key="i">
                  <td
                    v-for="c in columns"
                    :key="c.fieldname"
                    class="p-3"
                    :class="isNumeric(c) ? 'text-end tabular-nums' : 'text-start'"
                    :dir="isNumeric(c) ? 'ltr' : 'auto'"
                  >
                    {{ cell(row, c) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <Button
            v-if="!allShown"
            variant="subtle"
            class="h-11 w-full"
            :label="__('Show {0} more', [nextCount], 'Card Mobile')"
            :loading="loadingMore"
            data-testid="more"
            @click="showMore"
          />
          <p v-if="moreError" class="text-sm text-status-bad-fg" data-testid="more-error">
            {{ moreError }}
          </p>
          <!-- the Desk total row is the total of ALL rows of the report, so it says so, whatever is on screen -->
          <section
            v-if="result.total_row"
            class="space-y-1 card-surface p-3"
            data-testid="total-row"
          >
            <h2 class="text-label-md text-ink-gray-6">
              {{ __('Total of all {0} rows', [result.total], 'Card Mobile') }}
            </h2>
            <dl class="grid grid-cols-2 gap-x-3 text-sm font-semibold">
              <template v-for="c in columns" :key="c.fieldname">
                <template v-if="cell(result.total_row, c) !== ''">
                  <dt>{{ c.label }}</dt>
                  <dd class="text-end tabular-nums" dir="ltr">{{ cell(result.total_row, c) }}</dd>
                </template>
              </template>
            </dl>
          </section>
        </template>
      </template>
    </template>
  </div>
</template>
