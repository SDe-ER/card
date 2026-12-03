<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import ReasonDialog from '../components/ReasonDialog.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { formatAmount } from '../data/monthlyCards'
import {
  amendRun,
  approveRun,
  cancelRun,
  deleteRun,
  getRun,
  getRunAccess,
  prepareRun,
  returnRun,
  runState,
  submitRun,
  type RunAccess,
  type RunResult,
  type RunView,
} from '../data/periodRuns'
import { errorKind, type StateKind } from '../data/states'
import { __ } from '../i18n'

// One period run with Desk parity: its summary, whether its source documents changed since it was built, and the
// actions the server offers this user (prepare again, close, approve, return, cancel, amend, delete). The month-end
// rule and every role, tier and preparer rule are the server's: a refusal is shown as it comes.
const route = useRoute()
const router = useRouter()
const runName = String(route.params.name || '')
const access = ref<RunAccess | null>(null)
const view = ref<RunView | null>(null)
const error = ref('')
const kind = ref<StateKind>('error')
const problem = ref('')
const notes = ref<string[]>([])
const busy = ref(false)
const dialog = ref<'' | 'submit' | 'approve' | 'return' | 'cancel' | 'delete'>('')

const doc = computed(() => view.value?.doc)
const actions = computed(() => view.value?.actions)
const state = computed(() => view.value?.state)
const showMoney = computed(() => !!access.value?.view_money)
const monthName = (m?: string) =>
  m
    ? new Date(2000, Number(m) - 1, 1).toLocaleDateString(document.documentElement.lang || 'en', {
        month: 'long',
      })
    : ''

async function load() {
  error.value = ''
  try {
    access.value = await getRunAccess()
    view.value = await getRun(runName)
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
}
onMounted(load)

async function run(task: () => Promise<RunResult | void>, after?: (r: RunResult | void) => unknown) {
  busy.value = true
  problem.value = ''
  notes.value = []
  try {
    const result = await task()
    dialog.value = ''
    if (result) notes.value = result.messages
    if (after) await after(result)
    else view.value = await getRun(runName)
  } catch (e) {
    problem.value = errorText(e)
    dialog.value = ''
  } finally {
    busy.value = false
  }
}

const stamp = () => doc.value!.modified
const rebuild = () => run(() => prepareRun(doc.value!.company, doc.value!.month, doc.value!.year))
const submit = () => run(() => submitRun(runName, stamp()))
const approve = () => run(() => approveRun(runName, stamp()))
const giveBack = (reason: string) => run(() => returnRun(runName, reason, stamp()))
const cancel = () => run(() => cancelRun(runName, stamp()))
const amend = () =>
  run(
    () => amendRun(runName),
    (r) => r && router.replace({ name: 'PeriodRunView', params: { name: r.name } }),
  )
const remove = () =>
  run(
    async () => {
      await deleteRun(runName, stamp())
    },
    () => router.replace({ name: 'PeriodRuns' }),
  )

const badge = computed(() => (doc.value ? runState(doc.value) : 'Draft'))
</script>

<template>
  <TopBar :title="runName" back />
  <div class="p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!view" />
    <div v-else class="gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem]" data-testid="run-view">
      <aside class="mb-4 space-y-3 lg:order-2 lg:mb-0 lg:self-start">
        <section class="space-y-3 card-surface p-3" data-testid="summary">
          <div class="flex items-center justify-between gap-2">
            <StatusBadge :status="badge" />
            <span class="text-sm text-ink-gray-5">
              {{ __('Version', [], 'Card Mobile') }} {{ doc?.version }}
            </span>
          </div>
          <dl class="grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
            <dt class="text-ink-gray-5">{{ __('Source documents', [], 'Card Mobile') }}</dt>
            <dd class="text-end tabular-nums" data-testid="source-count">
              {{ doc?.source_count }}
            </dd>
            <template v-if="showMoney && doc?.supplier_total !== undefined">
              <dt class="text-ink-gray-5">{{ __('Supplier total', [], 'Card Mobile') }}</dt>
              <dd class="text-end tabular-nums" data-testid="supplier-total">
                {{ formatAmount(doc.supplier_total) }} {{ doc.currency }}
              </dd>
              <dt class="text-ink-gray-5">{{ __('Customer total', [], 'Card Mobile') }}</dt>
              <dd class="text-end tabular-nums" data-testid="customer-total">
                {{ formatAmount(doc.customer_total) }} {{ doc.currency }}
              </dd>
            </template>
            <template v-if="doc?.approved_by">
              <dt class="text-ink-gray-5">{{ __('Approved by', [], 'Card Mobile') }}</dt>
              <dd class="truncate text-end" dir="ltr">{{ doc.approved_by }}</dd>
            </template>
          </dl>
          <p v-if="doc?.self_approved" class="text-sm text-status-warn-fg">
            {{ __('Approved by its own preparer; marked for review.', [], 'Card Mobile') }}
          </p>
        </section>

        <p
          v-if="state && state.current"
          class="rounded-card border border-status-ok-line bg-status-ok-bg p-3 text-sm text-status-ok-fg"
          data-testid="current"
        >
          {{
            __(
              'The source documents of this period run are unchanged since it was built.',
              [],
              'Card Mobile',
            )
          }}
        </p>
        <p
          v-else-if="state"
          class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          data-testid="stale"
        >
          {{
            __(
              'The source documents of this period run changed after it was built; cancel and amend it to build a new version.',
              [],
              'Card Mobile',
            )
          }}
        </p>
        <p
          v-if="doc?.return_reason"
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
            (doc?.docstatus === 0 || badge === 'Pending')
          "
          class="rounded-card border border-status-info-line bg-status-info-bg p-3 text-sm text-status-info-fg"
          data-testid="month-end"
        >
          {{ actions.eligibility.message }}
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
            v-if="actions?.rebuild"
            variant="subtle"
            class="h-11"
            icon-left="lucide-refresh-cw"
            :loading="busy"
            :label="__('Build again', [], 'Card Mobile')"
            data-testid="rebuild"
            @click="rebuild"
          />
          <Button
            v-if="actions?.submit"
            variant="solid"
            theme="green"
            class="h-11"
            :label="__('Close the period', [], 'Card Mobile')"
            data-testid="submit"
            @click="dialog = 'submit'"
          />
          <Button
            v-if="actions?.approve"
            variant="solid"
            theme="green"
            class="h-11"
            :label="__('Approve period run', [], 'Card Mobile')"
            data-testid="approve"
            @click="dialog = 'approve'"
          />
          <Button
            v-if="actions?.return"
            variant="subtle"
            class="h-11"
            :label="__('Return period run', [], 'Card Mobile')"
            data-testid="return"
            @click="dialog = 'return'"
          />
          <Button
            v-if="actions?.cancel"
            variant="subtle"
            theme="red"
            class="h-11"
            :label="__('Cancel the period run', [], 'Card Mobile')"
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

      <main class="min-w-0 space-y-4 lg:order-1">
        <dl class="grid grid-cols-2 gap-x-3 gap-y-1 text-sm lg:grid-cols-4">
          <dt class="text-ink-gray-5">{{ __('Company', [], 'Card Mobile') }}</dt>
          <dd class="lg:col-span-3" dir="auto">{{ doc?.company }}</dd>
          <dt class="text-ink-gray-5">{{ __('Period', [], 'Card Mobile') }}</dt>
          <dd class="lg:col-span-3">{{ monthName(doc?.month) }} {{ doc?.year }}</dd>
        </dl>

        <section class="space-y-2">
          <h2 class="text-headline-sm font-semibold">
            {{ __('Source documents', [], 'Card Mobile') }}
          </h2>
          <ul class="divide-y divide-card-line card-surface" data-testid="sources">
            <li
              v-for="s in doc?.sources"
              :key="s.source_doctype + s.source_name"
              class="flex items-center justify-between gap-2 p-3 text-sm"
            >
              <span class="min-w-0">
                <span class="block truncate font-medium" dir="auto">
                  {{ s.source_name }}
                </span>
                <span class="block truncate text-ink-gray-5" dir="auto">
                  {{ [s.equipment, s.project, s.supplier || s.customer].filter(Boolean).join(' · ') }}
                </span>
              </span>
              <span v-if="showMoney" class="shrink-0 text-end tabular-nums">
                <span v-if="s.supplier_side" class="block">
                  {{ formatAmount(s.supplier_amount) }}
                </span>
                <span v-if="s.customer_side" class="block">
                  {{ formatAmount(s.customer_amount) }}
                </span>
              </span>
            </li>
          </ul>
          <p
            v-if="doc && doc.sources_total > doc.sources.length"
            class="text-sm text-ink-gray-5"
            data-testid="sources-capped"
          >
            {{ doc.sources.length }} / {{ doc.sources_total }}
          </p>
        </section>
      </main>
    </div>
  </div>

  <ReasonDialog
    :open="dialog === 'submit'"
    :title="__('Close this period?', [], 'Card Mobile')"
    :message="
      __(
        'Submitting the period run closes it. Its snapshot is frozen and goes to the approver.',
        [],
        'Card Mobile',
      )
    "
    :confirm-label="__('Close the period', [], 'Card Mobile')"
    :busy="busy"
    @update:open="dialog = $event ? 'submit' : ''"
    @confirm="submit"
  />
  <ReasonDialog
    :open="dialog === 'approve'"
    :title="__('Approve this period run?', [], 'Card Mobile')"
    :confirm-label="__('Approve period run', [], 'Card Mobile')"
    :busy="busy"
    @update:open="dialog = $event ? 'approve' : ''"
    @confirm="approve"
  />
  <ReasonDialog
    :open="dialog === 'return'"
    :title="__('Return period run', [], 'Card Mobile')"
    :confirm-label="__('Return period run', [], 'Card Mobile')"
    reason
    :busy="busy"
    @update:open="dialog = $event ? 'return' : ''"
    @confirm="giveBack"
  />
  <ReasonDialog
    :open="dialog === 'cancel'"
    :title="__('Cancel the period run', [], 'Card Mobile')"
    :confirm-label="__('Cancel the period run', [], 'Card Mobile')"
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'cancel' : ''"
    @confirm="cancel"
  />
  <ReasonDialog
    :open="dialog === 'delete'"
    :title="__('Delete this draft period run?', [], 'Card Mobile')"
    :confirm-label="__('Delete', [], 'Card Mobile')"
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'delete' : ''"
    @confirm="remove"
  />
</template>
