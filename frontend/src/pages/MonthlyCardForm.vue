<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, FormControl } from 'frappe-ui'
import LinkSearch from '../components/LinkSearch.vue'
import MonthlyCardAdjustments from '../components/MonthlyCardAdjustments.vue'
import MonthlyCardDays from '../components/MonthlyCardDays.vue'
import ReasonDialog from '../components/ReasonDialog.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import {
  amendCard,
  approveOpenMonthCard,
  cancelCard,
  deleteCard,
  formatAmount,
  getCard,
  getCardAccess,
  getNewCardDefaults,
  hoursOf,
  newDay,
  printUrl,
  RETURN_ACTION,
  reopenCard,
  runWorkflowAction,
  saveCard,
  savePayload,
  stateOf,
  submitCard,
  today,
  type AdjustmentRow,
  type CardAccess,
  type CardHeader,
  type CardView,
  type DayRow,
  type NewCardDefaults,
  type SaveResult,
  type StopReason,
} from '../data/monthlyCards'
import { formatHours } from '../data/management'
import { __ } from '../i18n'

// One monthly card with Desk parity: a new draft, a draft, an open-month card or an approved card. The server
// decides what the user sees and may do (card/mobile_monthly_cards.py); this page draws it and sends the typed
// values. Phone: one column. Wide screen (1024 px and up): the card on the left, state and actions on the right.
const route = useRoute()
const router = useRouter()
// fixed when the page opens: the global route changes before this page has left the screen
const isNew = route.name === 'MonthlyCardNew'
const cardName = String(route.params.name || '')

const access = ref<CardAccess | null>(null)
const view = ref<CardView | null>(null)
const defaults = ref<NewCardDefaults | null>(null)
const header = ref<Partial<CardHeader>>({})
const days = ref<DayRow[]>([])
const adjustments = ref<AdjustmentRow[]>([])
const stopReasons = ref<StopReason[] | null>(null)
const adjustmentTypes = ref<string[]>([])
const error = ref('')
const kind = ref<StateKind>('error')
const problem = ref('')
const notes = ref<string[]>([])
const busy = ref(false)
const dialog = ref<'cancel' | 'reopen' | 'return' | 'delete' | 'submit' | 'approve' | ''>('')

const now = today()
const options = (field: string) => access.value?.options[field] ?? []
const workStatus = computed(() => options('day_status')[0] ?? '')
const editState = computed<'draft' | 'open_month' | null>(() =>
  isNew ? 'draft' : (view.value?.actions.edit && view.value.actions.edit_state) || null,
)
const editable = computed(() => editState.value !== null)
const actions = computed(() => view.value?.actions ?? null)
const doc = computed(() => view.value?.doc ?? null)
const totals = computed(() => hoursOf(days.value, workStatus.value))
const period = computed(() => {
  const y = Number(header.value.year) || now.year
  const m = Number(header.value.month) || Number(now.month)
  const last = new Date(y, m, 0).getDate()
  const p = (n: number) => String(n).padStart(2, '0')
  return { start: `${y}-${p(m)}-01`, end: `${y}-${p(m)}-${p(last)}` }
})
const monthName = (m: string | undefined) =>
  m
    ? new Date(2000, Number(m) - 1, 1).toLocaleDateString(document.documentElement.lang || 'en', {
        month: 'long',
      })
    : ''
const monthOptions = computed(() =>
  options('month')
    .filter(Boolean)
    .map((m) => ({ label: monthName(m), value: m })),
)
const shiftOptions = computed(() => options('shift').map((s) => ({ label: __(s), value: s })))
const projectOptions = computed(() => {
  const names = isNew ? defaults.value?.projects ?? [] : [header.value.project].filter(Boolean)
  return (names as string[]).map((p) => ({ label: p, value: p }))
})
// the operator is typed only where the Desk form shows the field (company-owned machine or company operator)
const operatorShown = computed(() => {
  const own = isNew ? defaults.value?.equipment : doc.value
  const source = own as { ownership?: string | null; operator_on?: string | null } | null
  return !!source && (source.ownership === 'ملك' || source.operator_on === 'الشركة')
})
const showMoney = computed(() => !!access.value?.view_money)

function fill(v: CardView) {
  view.value = v
  const d = v.doc
  header.value = {
    equipment: d.equipment,
    equipment_name: d.equipment_name,
    project: d.project,
    company: d.company,
    month: d.month,
    year: d.year,
    shift: d.shift,
    operator: d.operator,
    operator_name: d.operator_name,
    site_location: d.site_location,
  }
  days.value = d.days.map((r) => ({ ...r }))
  adjustments.value = d.adjustments.map((r) => ({ ...r }))
  stopReasons.value = v.stop_reasons
  adjustmentTypes.value = v.adjustment_types
}

async function load() {
  error.value = ''
  try {
    access.value = await getCardAccess()
    if (access.value.mode !== 'full') return router.replace({ name: 'MonthlyCards' })
    if (isNew) {
      if (!access.value.create) return router.replace({ name: 'MonthlyCards' })
      header.value = {
        month: now.month,
        year: now.year,
        shift: options('shift')[0],
        equipment: '',
        project: null,
      }
      return
    }
    fill(await getCard(cardName))
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
}
load()

// A new card: once the machine, month and year are chosen the server says on which project the machine was and on
// which days; the day rows are built from that (not rebuilt over hours that were typed).
// The days now shown were built for this machine and month; only the newest answer is used.
let shownFor = ''
let good: Partial<CardHeader> = {}
let ask = 0
const hoursTyped = () => days.value.some((r) => Number(r.working_hours) > 0)
async function refreshDefaults() {
  const h = header.value
  if (!isNew || !h.equipment || !h.month || !h.year) return
  const next = `${h.equipment}|${h.month}|${h.year}`
  // as Desk: a new machine or month rebuilds the days and clears the typed hours, after a question
  if (
    shownFor &&
    next !== shownFor &&
    hoursTyped() &&
    !window.confirm(__('Rebuild the days? The hours typed are cleared.', [], 'Card Mobile'))
  ) {
    Object.assign(header.value, good)
    return
  }
  problem.value = ''
  const id = ++ask
  try {
    const d = await getNewCardDefaults(h.equipment, h.month, Number(h.year), h.project)
    if (id !== ask) return
    defaults.value = d
    h.project = d.project
    h.company = d.equipment.company
    h.site_location = d.equipment.site_location
    h.operator = d.equipment.operator
    stopReasons.value = d.stop_reasons
    adjustmentTypes.value = d.adjustment_types
    if (next !== shownFor || !hoursTyped())
      days.value = d.days.map((date) => newDay(date, workStatus.value))
    shownFor = next
    good = {
      equipment: h.equipment,
      equipment_name: h.equipment_name,
      month: h.month,
      year: h.year,
    }
  } catch (e) {
    if (id === ask) problem.value = errorText(e)
  }
}
watch(
  () => [header.value.equipment, header.value.month, header.value.year],
  (now, before) => {
    // a different machine starts without the project of the previous one
    if (now[0] !== before[0]) header.value.project = null
    refreshDefaults()
  },
)
const projectChosen = () => refreshDefaults()

const sameCard = computed(() =>
  (defaults.value?.existing ?? []).filter(
    (c) => c.shift === header.value.shift && (!c.project || c.project === header.value.project),
  ),
)

function shown(result: SaveResult) {
  notes.value = result.messages
}

async function run(task: () => Promise<unknown>, after?: () => void | Promise<void>) {
  busy.value = true
  problem.value = ''
  try {
    await task()
    dialog.value = ''
    await after?.()
  } catch (e) {
    problem.value = errorText(e)
    dialog.value = ''
  } finally {
    busy.value = false
  }
}
const reload = async () => fill(await getCard(doc.value?.name || cardName))

const save = () =>
  run(async () => {
    const state = editState.value === 'open_month' ? 'open_month' : 'draft'
    const result = await saveCard(
      savePayload(
        { name: doc.value?.name, modified: doc.value?.modified },
        header.value,
        days.value,
        adjustments.value,
        !!access.value?.write_money,
        state,
      ),
    )
    shown(result)
    if (isNew) await router.replace({ name: 'MonthlyCardView', params: { name: result.name } })
    else await reload()
  })

const submit = () =>
  run(async () => {
    shown(await submitCard(doc.value!.name, doc.value!.modified))
    await reload()
  })
const approve = () =>
  run(async () => {
    await approveOpenMonthCard(doc.value!.name)
    await reload()
  })
const cancel = (reason: string) =>
  run(async () => {
    await cancelCard(doc.value!.name, reason)
    await reload()
  })
const reopen = (reason: string) =>
  run(async () => {
    await reopenCard(doc.value!.name, reason)
    await reload()
  })
const remove = () =>
  run(async () => {
    await deleteCard(doc.value!.name)
    await router.replace({ name: 'MonthlyCards' })
  })
const amend = () =>
  run(async () => {
    const result = await amendCard(doc.value!.name)
    await router.replace({ name: 'MonthlyCardView', params: { name: result.name } })
  })
function workflow(action: string) {
  if (action === RETURN_ACTION) dialog.value = 'return'
  else
    run(async () => {
      shown(await runWorkflowAction(doc.value!.name, action, doc.value!.modified))
      await reload()
    })
}
const returnForCorrection = (reason: string) =>
  run(async () => {
    shown(await runWorkflowAction(doc.value!.name, RETURN_ACTION, doc.value!.modified, reason))
    await reload()
  })

const title = computed(() =>
  isNew ? __('New monthly card', [], 'Card Mobile') : doc.value?.name || cardName,
)
const stateLabel = computed(() => (doc.value ? stateOf(doc.value.docstatus) : 'Draft'))
</script>

<template>
  <TopBar :title="title" back>
    <a
      v-if="actions?.print"
      :href="printUrl(doc!.name)"
      target="_blank"
      rel="noopener"
      class="press flex size-11 items-center justify-center rounded-control"
      :aria-label="__('Print', [], 'Card Mobile')"
      data-testid="print"
    >
      <span class="lucide-printer size-5" aria-hidden="true" />
    </a>
  </TopBar>

  <div class="p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!access || (!isNew && !view)" />
    <div v-else class="gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem]" data-testid="card-form">
      <!-- state, totals and actions: first on a phone, the right column on a wide screen -->
      <aside class="mb-4 space-y-3 lg:order-2 lg:mb-0 lg:self-start">
        <section class="space-y-3 card-surface p-3" data-testid="summary">
          <div class="flex items-center justify-between gap-2">
            <StatusBadge :status="stateLabel" />
            <span v-if="doc?.workflow_state" class="text-sm text-ink-gray-5">{{
              __(doc.workflow_state)
            }}</span>
          </div>
          <dl class="grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
            <dt class="text-ink-gray-5">{{ __('Hours', [], 'Card Mobile') }}</dt>
            <dd class="text-end tabular-nums" data-testid="total-hours">
              {{ formatHours(editable ? totals.hours : doc?.total_working_hours) }}
            </dd>
            <dt class="text-ink-gray-5">{{ __('Working days', [], 'Card Mobile') }}</dt>
            <dd class="text-end tabular-nums">
              {{ editable ? totals.days : doc?.working_days ?? 0 }}
            </dd>
            <template v-if="showMoney && doc">
              <dt class="text-ink-gray-5">{{ __('Amount', [], 'Card Mobile') }}</dt>
              <dd class="text-end tabular-nums" data-testid="amount">
                {{ formatAmount(doc.amount) }}
              </dd>
              <dt class="text-ink-gray-5">{{ __('Additions', [], 'Card Mobile') }}</dt>
              <dd class="text-end tabular-nums">{{ formatAmount(doc.total_additions) }}</dd>
              <dt class="text-ink-gray-5">{{ __('Deductions', [], 'Card Mobile') }}</dt>
              <dd class="text-end tabular-nums">{{ formatAmount(doc.total_deductions) }}</dd>
              <dt class="font-medium">{{ __('Net amount', [], 'Card Mobile') }}</dt>
              <dd class="text-end font-medium tabular-nums" data-testid="net-amount">
                {{ formatAmount(doc.net_amount) }}
              </dd>
              <template v-if="doc.customer_net_amount">
                <dt class="text-ink-gray-5">{{ __('Customer net amount', [], 'Card Mobile') }}</dt>
                <dd class="text-end tabular-nums">{{ formatAmount(doc.customer_net_amount) }}</dd>
              </template>
            </template>
            <template v-if="doc?.approved_by">
              <dt class="text-ink-gray-5">{{ __('Approved by', [], 'Card Mobile') }}</dt>
              <dd class="truncate text-end" dir="ltr">{{ doc.approved_by }}</dd>
            </template>
            <template v-if="doc?.purchase_invoice">
              <dt class="text-ink-gray-5">{{ __('Purchase Invoice') }}</dt>
              <dd class="truncate text-end" dir="ltr">{{ doc.purchase_invoice }}</dd>
            </template>
            <template v-if="doc?.sales_invoice">
              <dt class="text-ink-gray-5">{{ __('Sales Invoice') }}</dt>
              <dd class="truncate text-end" dir="ltr">{{ doc.sales_invoice }}</dd>
            </template>
          </dl>
          <p v-if="doc?.self_approved" class="text-sm text-status-warn-fg">
            {{ __('Approved by its own preparer; marked for review.', [], 'Card Mobile') }}
          </p>
        </section>

        <p
          v-if="doc?.return_reason && doc.docstatus === 0"
          class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          dir="auto"
          data-testid="return-reason"
        >
          {{ __('Returned for correction', [], 'Card Mobile') }}: {{ doc.return_reason }}
        </p>
        <p
          v-if="
            actions &&
            !actions.eligibility.eligible &&
            (doc?.docstatus === 0 || actions.edit_state === 'open_month')
          "
          class="rounded-card border border-status-info-line bg-status-info-bg p-3 text-sm text-status-info-fg"
          data-testid="month-end"
        >
          {{ actions.eligibility.message }}
        </p>
        <p
          v-if="actions?.edit_state === 'open_month'"
          class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
        >
          {{
            __(
              'Provisional: the month is open and the card is not finally approved.',
              [],
              'Card Mobile',
            )
          }}
        </p>
        <p
          v-if="problem"
          class="rounded-card border border-status-bad-line bg-status-bad-bg p-3 text-sm text-status-bad-fg"
          role="alert"
          data-testid="problem"
        >
          {{ problem }}
        </p>
        <ul
          v-if="notes.length"
          class="space-y-1 rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          data-testid="notes"
        >
          <li v-for="n in notes" :key="n">{{ n }}</li>
        </ul>

        <div class="grid gap-2" data-testid="actions">
          <Button
            v-if="editable"
            variant="solid"
            theme="blue"
            class="h-11"
            icon-left="lucide-save"
            :loading="busy"
            :label="__('Save', [], 'Card Mobile')"
            data-testid="save"
            @click="save"
          />
          <Button
            v-if="actions?.submit"
            variant="solid"
            theme="green"
            class="h-11"
            :label="__('Submit', [], 'Card Mobile')"
            data-testid="submit"
            @click="dialog = 'submit'"
          />
          <Button
            v-for="a in actions?.workflow.actions ?? []"
            :key="a.action"
            variant="subtle"
            class="h-11"
            :label="__(a.action)"
            data-testid="workflow-action"
            @click="workflow(a.action)"
          />
          <Button
            v-if="actions?.approve_open_month"
            variant="solid"
            theme="green"
            class="h-11"
            :label="__('Approve', [], 'Card Mobile')"
            data-testid="approve"
            @click="dialog = 'approve'"
          />
          <Button
            v-if="actions?.reopen"
            variant="subtle"
            class="h-11"
            :label="__('Reopen for open month', [], 'Card Mobile')"
            data-testid="reopen"
            @click="dialog = 'reopen'"
          />
          <Button
            v-if="actions?.cancel"
            variant="subtle"
            theme="red"
            class="h-11"
            :label="__('Cancel the card', [], 'Card Mobile')"
            data-testid="cancel"
            @click="dialog = 'cancel'"
          />
          <Button
            v-if="actions?.amend"
            variant="solid"
            theme="blue"
            class="h-11"
            :label="__('Amend', [], 'Card Mobile')"
            data-testid="amend"
            @click="amend"
          />
          <Button
            v-if="actions?.delete"
            variant="ghost"
            theme="red"
            class="h-11"
            icon-left="lucide-trash-2"
            :label="__('Delete', [], 'Card Mobile')"
            data-testid="delete"
            @click="dialog = 'delete'"
          />
        </div>
      </aside>

      <main class="min-w-0 space-y-5 lg:order-1">
        <section class="space-y-3" data-testid="header">
          <div v-if="isNew" class="grid grid-cols-2 gap-2 lg:grid-cols-4">
            <div class="col-span-2">
              <LinkSearch
                v-model="header.equipment"
                doctype="Card Equipment"
                :label="__('Equipment', [], 'Card Mobile')"
                :shown="header.equipment_name"
                @picked="(o) => (header.equipment_name = o.label)"
              />
            </div>
            <FormControl
              v-model="header.month"
              type="select"
              :placeholder="__('Select', [], 'Card Mobile')"
              size="md"
              :options="monthOptions"
              :label="__('Month', [], 'Card Mobile')"
            />
            <FormControl
              v-model="header.year"
              type="number"
              size="md"
              :label="__('Year', [], 'Card Mobile')"
            />
          </div>
          <dl v-else class="grid grid-cols-2 gap-x-3 gap-y-1 text-sm lg:grid-cols-4">
            <dt class="text-ink-gray-5">{{ __('Equipment', [], 'Card Mobile') }}</dt>
            <dd class="col-span-1 lg:col-span-3" dir="auto">
              {{ doc?.equipment_name || doc?.equipment }}
            </dd>
            <dt class="text-ink-gray-5">{{ __('Period', [], 'Card Mobile') }}</dt>
            <dd class="lg:col-span-3">{{ monthName(doc?.month) }} {{ doc?.year }}</dd>
            <dt class="text-ink-gray-5">{{ __('Company', [], 'Card Mobile') }}</dt>
            <dd class="lg:col-span-3" dir="auto">{{ doc?.company }}</dd>
          </dl>

          <p
            v-if="isNew && sameCard.length"
            class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
            data-testid="duplicate"
          >
            {{ __('A card already exists for the same equipment and month:', [], 'Card Mobile') }}
            {{ sameCard.map((c) => c.name).join(', ') }}
          </p>

          <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
            <FormControl
              v-if="isNew && projectOptions.length > 1"
              v-model="header.project"
              type="select"
              :placeholder="__('Select', [], 'Card Mobile')"
              size="md"
              :options="projectOptions"
              :label="__('Project', [], 'Card Mobile')"
              @update:model-value="projectChosen"
            />
            <div v-else class="text-sm">
              <p class="text-ink-gray-5">{{ __('Project', [], 'Card Mobile') }}</p>
              <p dir="auto">{{ header.project || '—' }}</p>
            </div>
            <FormControl
              v-if="editState === 'draft'"
              v-model="header.shift"
              type="select"
              :placeholder="__('Select', [], 'Card Mobile')"
              size="md"
              :options="shiftOptions"
              :label="__('Shift type', [], 'Card Mobile')"
            />
            <div v-else class="text-sm">
              <p class="text-ink-gray-5">{{ __('Shift type', [], 'Card Mobile') }}</p>
              <p>{{ header.shift ? __(header.shift) : '' }}</p>
            </div>
            <FormControl
              v-if="editable"
              v-model="header.site_location"
              type="text"
              size="md"
              :label="__('Location', [], 'Card Mobile')"
            />
            <div v-else class="text-sm">
              <p class="text-ink-gray-5">{{ __('Location', [], 'Card Mobile') }}</p>
              <p dir="auto">{{ header.site_location || '—' }}</p>
            </div>
            <template v-if="operatorShown">
              <LinkSearch
                v-if="editState === 'draft'"
                v-model="header.operator"
                doctype="Employee"
                :label="__('Operator', [], 'Card Mobile')"
                :shown="header.operator_name"
                @picked="(o) => (header.operator_name = o.label)"
              />
              <div v-else class="text-sm">
                <p class="text-ink-gray-5">{{ __('Operator', [], 'Card Mobile') }}</p>
                <p dir="auto">{{ header.operator_name || '—' }}</p>
              </div>
            </template>
          </div>
        </section>

        <section class="space-y-2">
          <h2 class="text-headline-sm font-semibold">{{ __('Days', [], 'Card Mobile') }}</h2>
          <p v-if="isNew && !days.length" class="rounded-card bg-card-section p-3 text-ink-gray-6">
            {{
              header.equipment
                ? __(
                    'No days to record: the machine has no approved transport in this month.',
                    [],
                    'Card Mobile',
                  )
                : __('Choose the equipment and the month to list the days.', [], 'Card Mobile')
            }}
          </p>
          <MonthlyCardDays
            v-else
            v-model="days"
            :editable="editable"
            :statuses="options('day_status')"
            :work-status="workStatus"
            :stop-reasons="stopReasons"
          />
        </section>

        <section class="space-y-2">
          <h2 class="text-headline-sm font-semibold">
            {{ __('Additions and deductions', [], 'Card Mobile') }}
          </h2>
          <MonthlyCardAdjustments
            v-model="adjustments"
            :editable="editable"
            :types="options('adjustment_type')"
            :sides="options('side')"
            :type-names="adjustmentTypes"
            :show-money="showMoney"
            :write-money="!!access?.write_money"
            :period-start="period.start"
            :period-end="period.end"
          />
        </section>

        <Button
          v-if="editable"
          variant="solid"
          theme="blue"
          class="h-11 w-full lg:hidden"
          :loading="busy"
          :label="__('Save', [], 'Card Mobile')"
          @click="save"
        />
      </main>
    </div>
  </div>

  <ReasonDialog
    :open="dialog === 'submit'"
    :title="__('Submit this card?', [], 'Card Mobile')"
    :message="
      __(
        'Submitting is the approval of the card. Its days and amounts are then frozen.',
        [],
        'Card Mobile',
      )
    "
    :confirm-label="__('Submit', [], 'Card Mobile')"
    :busy="busy"
    @update:open="dialog = $event ? 'submit' : ''"
    @confirm="submit"
  />
  <ReasonDialog
    :open="dialog === 'approve'"
    :title="__('Approve this card?', [], 'Card Mobile')"
    :message="__('Its days and amounts are then frozen.', [], 'Card Mobile')"
    :confirm-label="__('Approve', [], 'Card Mobile')"
    :busy="busy"
    @update:open="dialog = $event ? 'approve' : ''"
    @confirm="approve"
  />
  <ReasonDialog
    :open="dialog === 'cancel'"
    :title="__('Cancel the card', [], 'Card Mobile')"
    :confirm-label="__('Cancel with this reason', [], 'Card Mobile')"
    reason
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'cancel' : ''"
    @confirm="cancel"
  />
  <ReasonDialog
    :open="dialog === 'reopen'"
    :title="__('Reopen for open month', [], 'Card Mobile')"
    :confirm-label="__('Reopen', [], 'Card Mobile')"
    reason
    :busy="busy"
    @update:open="dialog = $event ? 'reopen' : ''"
    @confirm="reopen"
  />
  <ReasonDialog
    :open="dialog === 'return'"
    :title="__('Return for Correction')"
    :confirm-label="__('Return for Correction')"
    reason
    :busy="busy"
    @update:open="dialog = $event ? 'return' : ''"
    @confirm="returnForCorrection"
  />
  <ReasonDialog
    :open="dialog === 'delete'"
    :title="__('Delete this draft card?', [], 'Card Mobile')"
    :confirm-label="__('Delete', [], 'Card Mobile')"
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'delete' : ''"
    @confirm="remove"
  />
</template>
