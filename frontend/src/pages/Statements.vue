<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, FormControl } from 'frappe-ui'
import PartySearch from '../components/PartySearch.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import {
  buildFilters,
  dataColumns,
  depth,
  downloadPdf,
  formatCell,
  getAccess,
  getStatement,
  isNumeric,
  OWNED_TYPE,
  previousMonth,
  SUPPLIER_TYPE,
  type Statement,
  type StatementAccess,
  type StatementColumn,
  type StatementFilters,
  type StatementKind,
} from '../data/statements'
import { __ } from '../i18n'

// Customer and supplier statements (issues #365, #369): the Desk report and the Desk PDF, read only. The server
// decides who may run each statement and returns the rows; this page sends the filters and draws the answer.
const router = useRouter()
const access = ref<StatementAccess | null>(null)
const kind = ref<StatementKind>('customer')
const company = ref('')
const party = ref('')
const statementType = ref(SUPPLIER_TYPE)
const start = previousMonth()
const fromMonth = ref(start.month)
const fromYear = ref(start.year)
const toMonth = ref(start.month)
const toYear = ref(start.year)
const fromDate = ref('')
const toDate = ref('')
const includeDraft = ref(false)
const result = ref<Statement | null>(null)
const shown = ref<StatementFilters | null>(null)
const loading = ref(false)
const pdfBusy = ref(false)
const error = ref('')
const pdfError = ref('')
const errorState = ref<StateKind>('error')
let ask = 0

const locale = document.documentElement.lang || undefined
const monthName = (m: string) =>
  new Date(2000, Number(m) - 1, 1).toLocaleDateString(locale, { month: 'long' })
const monthOptions = Array.from({ length: 12 }, (_, i) => {
  const value = String(i + 1).padStart(2, '0')
  return { label: monthName(value), value }
})
const kinds = computed(() =>
  (['customer', 'supplier'] as StatementKind[]).filter((k) => access.value?.[k]),
)
const kindLabel = (k: StatementKind) =>
  k === 'customer'
    ? __('Customer statement', [], 'Card Mobile')
    : __('Supplier statement', [], 'Card Mobile')
const typeOptions = computed(() => [
  { label: __('Supplier'), value: SUPPLIER_TYPE },
  { label: __('Owned equipment', [], 'Card Mobile'), value: OWNED_TYPE },
])
const companyOptions = computed(() =>
  (access.value?.companies ?? []).map((c) => ({ label: c, value: c })),
)
const needsParty = computed(
  () => kind.value === 'customer' || statementType.value === SUPPLIER_TYPE,
)
// a date range needs both dates (the report refuses one alone)
const rangeOk = computed(() => kind.value !== 'supplier' || !!fromDate.value === !!toDate.value)
const canRun = computed(
  () => !!company.value && (!needsParty.value || !!party.value) && rangeOk.value,
)
const columns = computed(() => dataColumns(result.value?.columns ?? []))

onMounted(async () => {
  try {
    const a = await getAccess()
    access.value = a
    kind.value = a.customer ? 'customer' : 'supplier'
    // the server leaves the company empty when the user must choose one of several (as Desk does)
    company.value = a.company ?? (a.companies.length === 1 ? a.companies[0] : '')
    includeDraft.value = !!a.include_draft
    if (a.statement_type) statementType.value = a.statement_type
  } catch (e) {
    error.value = errorText(e)
    errorState.value = errorKind(e)
  }
})

function currentFilters(): StatementFilters {
  return buildFilters({
    kind: kind.value,
    company: company.value,
    party: party.value,
    statementType: statementType.value,
    fromMonth: fromMonth.value,
    fromYear: fromYear.value,
    toMonth: toMonth.value,
    toYear: toYear.value,
    fromDate: fromDate.value,
    toDate: toDate.value,
    includeDraft: includeDraft.value,
  })
}

async function run() {
  if (!canRun.value) return
  const id = ++ask
  loading.value = true
  error.value = ''
  pdfError.value = ''
  const filters = currentFilters()
  try {
    const answer = await getStatement(kind.value, filters)
    if (id !== ask) return
    result.value = answer
    shown.value = filters
  } catch (e) {
    if (id !== ask) return
    result.value = null
    error.value = errorText(e)
    errorState.value = errorKind(e)
  } finally {
    if (id === ask) loading.value = false
  }
}

async function pdf() {
  if (!shown.value || !result.value) return
  pdfBusy.value = true
  pdfError.value = ''
  try {
    // the PDF of the filters the screen shows, not of a form edited after the run
    await downloadPdf(result.value.kind, shown.value)
  } catch (e) {
    // the statement stays on screen; only the PDF failed
    pdfError.value = errorText(e)
  } finally {
    pdfBusy.value = false
  }
}

function reset(k: StatementKind) {
  // an answer still on its way belongs to the old kind or company: drop it
  ask++
  loading.value = false
  kind.value = k
  party.value = ''
  result.value = null
  shown.value = null
  error.value = ''
  pdfError.value = ''
}
const cell = (row: Record<string, unknown>, c: StatementColumn) =>
  formatCell(row[c.fieldname], c, locale)
// the data columns of a row that have a value (a phone shows only those)
const facts = (row: Record<string, unknown>) =>
  columns.value.map((c) => ({ c, text: cell(row, c) })).filter((f) => f.text !== '')
const tileText = (value: unknown, datatype?: string) =>
  formatCell(value, { fieldname: 'v', label: '', fieldtype: datatype }, locale)
</script>

<template>
  <TopBar :title="__('Statements', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <StateView
      v-if="error && !access"
      :kind="errorState"
      :message="error"
      retry
      @retry="router.go(0)"
    />
    <SkeletonRows v-else-if="!access" />
    <template v-else>
      <div v-if="kinds.length > 1" class="grid grid-cols-2 gap-2">
        <Button
          v-for="k in kinds"
          :key="k"
          :variant="kind === k ? 'solid' : 'subtle'"
          :theme="kind === k ? 'blue' : 'gray'"
          class="h-11"
          :label="kindLabel(k)"
          :data-testid="'kind-' + k"
          @click="reset(k)"
        />
      </div>

      <form class="grid grid-cols-2 gap-2 lg:grid-cols-4" @submit.prevent="run">
        <FormControl
          v-if="companyOptions.length > 1"
          v-model="company"
          type="select"
          size="md"
          class="col-span-2 lg:col-span-1"
          :options="companyOptions"
          :label="__('Company')"
          @update:model-value="reset(kind)"
        />
        <FormControl
          v-if="kind === 'supplier'"
          v-model="statementType"
          type="select"
          size="md"
          class="col-span-2 lg:col-span-1"
          :options="typeOptions"
          :label="__('Statement type', [], 'Card Mobile')"
        />
        <PartySearch
          v-if="needsParty"
          v-model="party"
          class="col-span-2 lg:col-span-1"
          :kind="kind"
          :company="company"
          :label="kind === 'customer' ? __('Customer') : __('Supplier')"
        />
        <FormControl
          v-model="fromMonth"
          type="select"
          size="md"
          :options="monthOptions"
          :label="__('From month')"
        />
        <FormControl v-model="fromYear" type="number" size="md" :label="__('From year')" />
        <FormControl
          v-model="toMonth"
          type="select"
          size="md"
          :options="monthOptions"
          :label="__('To month')"
        />
        <FormControl v-model="toYear" type="number" size="md" :label="__('To year')" />
        <template v-if="kind === 'supplier'">
          <FormControl
            v-model="fromDate"
            type="date"
            size="md"
            :label="__('From date')"
            :placeholder="__('Select date', [], 'Card Mobile')"
          />
          <FormControl
            v-model="toDate"
            type="date"
            size="md"
            :label="__('To date')"
            :placeholder="__('Select date', [], 'Card Mobile')"
          />
        </template>
        <FormControl
          v-model="includeDraft"
          type="checkbox"
          class="col-span-2"
          :label="__('Include drafts')"
        />
        <Button
          type="submit"
          variant="solid"
          theme="blue"
          class="col-span-2 h-12 lg:col-span-1"
          :disabled="!canRun"
          :loading="loading"
          icon-left="lucide-file-text"
          :label="__('Show statement', [], 'Card Mobile')"
          data-testid="run"
        />
      </form>

      <StateView v-if="error" :kind="errorState" :message="error" retry @retry="run" />
      <SkeletonRows v-else-if="loading" />
      <template v-else-if="result">
        <p v-if="result.message" class="rounded-card bg-card-section p-3 text-sm">
          {{ result.message }}
        </p>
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
        <div class="flex flex-wrap items-center justify-end gap-2">
          <p v-if="pdfError" class="grow text-sm text-status-bad-fg" data-testid="pdf-error">
            {{ pdfError }}
          </p>
          <Button
            variant="subtle"
            icon-left="lucide-download"
            :label="pdfError ? __('Try again', [], 'Card Mobile') : __('PDF', [], 'Card Mobile')"
            :loading="pdfBusy"
            :disabled="!result.rows.length"
            data-testid="pdf"
            @click="pdf"
          />
        </div>
        <StateView
          v-if="!result.rows.length"
          kind="empty"
          :title="__('No rows for this period.', [], 'Card Mobile')"
        />
        <template v-else>
          <!-- phone: one block per row, indented by its level -->
          <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="rows">
            <li
              v-for="(row, i) in result.rows"
              :key="String(row.row_id ?? i)"
              class="space-y-1 p-3"
              :style="{ paddingInlineStart: 0.75 + depth(row) * 0.75 + 'rem' }"
            >
              <p class="font-medium" :class="{ 'font-semibold': row.bold }" dir="auto">
                {{ row.label }}
              </p>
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
                  <th class="p-3 text-start">{{ __('Description', [], 'Card Mobile') }}</th>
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
                <tr v-for="(row, i) in result.rows" :key="String(row.row_id ?? i)">
                  <td
                    class="p-3"
                    :class="{ 'font-semibold': row.bold }"
                    :style="{ paddingInlineStart: 0.75 + depth(row) * 1.25 + 'rem' }"
                    dir="auto"
                  >
                    {{ row.label }}
                  </td>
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
        </template>
      </template>
    </template>
  </div>
</template>
