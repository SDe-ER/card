<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Badge, Button } from 'frappe-ui'
import DocFormFields from '../components/DocFormFields.vue'
import FinancialDecisionDialog from '../components/FinancialDecisionDialog.vue'
import ReasonDialog from '../components/ReasonDialog.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import {
  copyDoc,
  deleteDoc,
  getDoc,
  getDocForm,
  newValues,
  saveDoc,
  savePayload,
  type DocForm,
  type DocValues,
} from '../data/docs'
import {
  amendTransport,
  cancelTransport,
  getTransportActions,
  printUrl,
  RETURN_ACTION,
  runTransportAction,
  stateOf,
  submitTransport,
  type TransportActions,
} from '../data/transport'
import { __ } from '../i18n'

// One equipment transport with Desk parity (phase c): new, edit a draft, submit (approve), workflow actions,
// cancel with a reason, amend, print and the financial decision (an accountant role). Every button is drawn
// from the server's answer and checked again by the server. Nothing is posted to the ledger from here.
const route = useRoute()
const router = useRouter()
const isNew = ref(!route.params.name)
const recordName = ref(String(route.params.name || ''))

const form = ref<DocForm | null>(null)
const doc = ref<DocValues>({})
const stored = ref<{ name?: string; modified?: string }>({})
const actions = ref<TransportActions | null>(null)
// the form as last loaded or saved: a Submit or a workflow action acts on the STORED transport, so it waits for Save
const snapshot = ref('')
const error = ref('')
const kind = ref<StateKind>('error')
const problem = ref('')
const notes = ref<string[]>([])
const busy = ref(false)
const dialog = ref<'' | 'submit' | 'cancel' | 'delete' | 'return' | 'decision'>('')

const dirty = computed(() => !isNew.value && JSON.stringify(doc.value) !== snapshot.value)
const docstatus = computed(() => (isNew.value ? 0 : Number(doc.value.docstatus ?? 0)))
const editable = computed(() => (isNew.value ? !!form.value?.create : !!actions.value?.edit))
const title = computed(() =>
  isNew.value ? __('New transport', [], 'Card Mobile') : recordName.value,
)
const stateLabel = computed(() => __(stateOf(docstatus.value), [], 'Card Mobile'))
const tone = computed(() =>
  docstatus.value === 1 ? 'green' : docstatus.value === 2 ? 'gray' : 'amber',
)

async function refresh() {
  const view = await getDoc('Equipment Transport', recordName.value)
  doc.value = copyDoc(view.doc)
  stored.value = { name: view.doc.name, modified: view.doc.modified }
  actions.value = await getTransportActions(recordName.value)
  snapshot.value = JSON.stringify(doc.value)
}

async function load() {
  error.value = ''
  try {
    form.value = await getDocForm('Equipment Transport')
    if (isNew.value) {
      if (!form.value.create) return router.replace({ name: 'Transports' })
      doc.value = newValues(form.value)
      return
    }
    await refresh()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
}
load()

async function run(task: () => Promise<void>) {
  busy.value = true
  problem.value = ''
  try {
    await task()
  } catch (e) {
    problem.value = errorText(e)
  } finally {
    busy.value = false
  }
}

const save = () =>
  run(async () => {
    const result = await saveDoc(
      'Equipment Transport',
      savePayload(form.value!, doc.value, stored.value),
    )
    notes.value = result.messages
    const created = isNew.value
    isNew.value = false
    recordName.value = result.name
    await refresh()
    if (created) await router.replace({ name: 'TransportView', params: { name: result.name } })
  })
const submit = () =>
  run(async () => {
    const r = await submitTransport(recordName.value, stored.value.modified ?? '')
    notes.value = r.messages
    dialog.value = ''
    await refresh()
  })
const cancel = (reason: string) =>
  run(async () => {
    await cancelTransport(recordName.value, reason)
    dialog.value = ''
    await refresh()
  })
const workflow = (action: string) =>
  action === RETURN_ACTION
    ? (dialog.value = 'return')
    : run(async () => {
        const r = await runTransportAction(recordName.value, action, stored.value.modified ?? '')
        notes.value = r.messages
        await refresh()
      })
const giveBack = (reason: string) =>
  run(async () => {
    await runTransportAction(recordName.value, RETURN_ACTION, stored.value.modified ?? '', reason)
    dialog.value = ''
    await refresh()
  })
const amend = () =>
  run(async () => {
    const r = await amendTransport(recordName.value)
    recordName.value = r.name
    await router.push({ name: 'TransportView', params: { name: r.name } })
    await refresh()
  })
const remove = () =>
  run(async () => {
    await deleteDoc('Equipment Transport', recordName.value)
    dialog.value = ''
    await router.replace({ name: 'Transports' })
  })
</script>

<template>
  <TopBar :title="title" back>
    <Badge v-if="!isNew" :theme="tone" size="md" :label="stateLabel" data-testid="state" />
  </TopBar>
  <div class="p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!form || (!isNew && !stored.name)" />
    <div v-else class="gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_20rem]" data-testid="doc-editor">
      <aside class="mb-4 space-y-3 lg:order-2 lg:mb-0 lg:self-start">
        <p
          v-if="actions?.return_reason"
          class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          data-testid="return-reason"
        >
          {{ __('Returned for correction', [], 'Card Mobile') }}: {{ actions.return_reason }}
        </p>
        <p
          v-if="actions?.financial.author_blocked"
          class="rounded-card bg-card-section p-3 text-sm text-ink-gray-6"
          data-testid="author-blocked"
        >
          {{
            __(
              'You entered, edited or submitted this transport, so another Accounts Manager records its financial decision.',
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
        >
          <li v-for="n in notes" :key="n">{{ n }}</li>
        </ul>
        <p
          v-if="dirty && (actions?.submit || actions?.workflow.actions.length)"
          class="rounded-card bg-card-section p-3 text-sm text-ink-gray-6"
          data-testid="save-first"
        >
          {{
            __(
              'Save your changes first: the buttons below act on the saved transport.',
              [],
              'Card Mobile',
            )
          }}
        </p>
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
            :disabled="dirty"
            variant="solid"
            theme="green"
            class="h-11"
            icon-left="lucide-check"
            :label="__('Submit', [], 'Card Mobile')"
            data-testid="submit"
            @click="dialog = 'submit'"
          />
          <Button
            v-for="a in actions?.workflow.actions ?? []"
            :key="a.action"
            :disabled="dirty"
            variant="subtle"
            class="h-11"
            :label="__(a.action, [], 'Card Mobile')"
            :data-testid="`workflow-${a.action}`"
            @click="workflow(a.action)"
          />
          <Button
            v-if="actions?.financial.available"
            variant="subtle"
            class="h-11"
            icon-left="lucide-scale"
            :label="__('Record financial decision', [], 'Card Mobile')"
            data-testid="financial"
            @click="dialog = 'decision'"
          />
          <Button
            v-if="actions?.cancel"
            variant="subtle"
            theme="red"
            class="h-11"
            :label="__('Cancel transport', [], 'Card Mobile')"
            data-testid="cancel"
            @click="dialog = 'cancel'"
          />
          <Button
            v-if="actions?.amend"
            variant="subtle"
            class="h-11"
            :loading="busy"
            :label="__('Amend', [], 'Card Mobile')"
            data-testid="amend"
            @click="amend"
          />
          <a
            v-if="!isNew && actions?.print"
            :href="printUrl(recordName)"
            target="_blank"
            rel="noopener"
            class="press flex h-11 items-center justify-center rounded-card border border-card-line text-sm"
            data-testid="print"
          >
            {{ __('Print', [], 'Card Mobile') }}
          </a>
          <Button
            v-if="!isNew && actions?.delete"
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
        <DocFormFields v-model="doc" :form="form" :editable="editable" />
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
    :title="__('Submit this transport?', [], 'Card Mobile')"
    :message="
      __(
        'Submitting is the approval of the transport. The machines move to the destination.',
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
    :open="dialog === 'cancel'"
    :title="__('Cancel transport', [], 'Card Mobile')"
    :confirm-label="__('Cancel transport', [], 'Card Mobile')"
    reason
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'cancel' : ''"
    @confirm="cancel"
  />
  <ReasonDialog
    :open="dialog === 'return'"
    :title="__('Return for correction', [], 'Card Mobile')"
    :confirm-label="__('Return for correction', [], 'Card Mobile')"
    reason
    :busy="busy"
    @update:open="dialog = $event ? 'return' : ''"
    @confirm="giveBack"
  />
  <ReasonDialog
    :open="dialog === 'delete'"
    :title="__('Delete this record?', [], 'Card Mobile')"
    :confirm-label="__('Delete', [], 'Card Mobile')"
    danger
    :busy="busy"
    @update:open="dialog = $event ? 'delete' : ''"
    @confirm="remove"
  />
  <FinancialDecisionDialog
    v-if="actions?.financial.available"
    :open="dialog === 'decision'"
    :transport="recordName"
    :decisions="actions.financial.decisions"
    @update:open="dialog = $event ? 'decision' : ''"
    @done="refresh"
  />
</template>
