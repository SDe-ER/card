<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import DocFormFields from '../components/DocFormFields.vue'
import ReasonDialog from '../components/ReasonDialog.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import UnitActions from '../components/UnitActions.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import {
  copyDoc,
  deleteDoc,
  expiryAlerts,
  fieldOf,
  getDoc,
  getDocForm,
  listDocs,
  newValues,
  saveDoc,
  savePayload,
  type DocForm,
  type DocType,
  type DocValues,
  type ListRow,
  type RowValues,
} from '../data/docs'
import { __ } from '../i18n'

// One record of Card Equipment or Card Equipment Assignment with Desk parity (phase b): new, view or edit, as the
// user's roles allow. The form comes from the DocType's meta (card/mobile_docs.py); a field above the user's read
// level is not in it. Phone: one column. Wide screen: four columns and a side column.
const route = useRoute()
const router = useRouter()
// fixed when the page opens: the global route changes before this page has left the screen
const doctype = route.meta.doctype as DocType
// refs: a new record that was just saved is an existing one from then on (a second Save must not insert again)
const isNew = ref(!route.params.name)
const recordName = ref(String(route.params.name || ''))

const form = ref<DocForm | null>(null)
const doc = ref<DocValues>({})
const stored = ref<{ name?: string; modified?: string }>({})
const canEdit = ref(false)
const canDelete = ref(false)
const assignments = ref<ListRow[] | null>(null)
const assignmentForm = ref<DocForm | null>(null)
const error = ref('')
const kind = ref<StateKind>('error')
const problem = ref('')
const notes = ref<string[]>([])
const busy = ref(false)
const confirmDelete = ref(false)

const editable = computed(() => (isNew.value ? !!form.value?.create : canEdit.value))
const title = computed(() => {
  if (isNew.value)
    return doctype === 'Card Equipment'
      ? __('New equipment', [], 'Card Mobile')
      : __('New assignment', [], 'Card Mobile')
  return String(doc.value.equipment_name || doc.value.name || recordName.value)
})
const alerts = computed(() =>
  form.value && doctype === 'Card Equipment' ? expiryAlerts(doc.value, form.value) : [],
)
const components = computed(() => (doc.value.components as RowValues[] | undefined) ?? [])
const componentsWritable = computed(
  () => !!fieldOf(form.value ?? ({ sections: [] } as unknown as DocForm), 'components')?.write,
)

function fill(view: { doc: DocValues; actions: { edit: boolean; delete: boolean } }) {
  doc.value = copyDoc(view.doc)
  stored.value = { name: view.doc.name, modified: view.doc.modified }
  canEdit.value = view.actions.edit
  canDelete.value = view.actions.delete
}

async function loadAssignments() {
  // the assignments of this machine under the user's own right on them (a Card Supervisor has none)
  try {
    assignmentForm.value = await getDocForm('Card Equipment Assignment')
    assignments.value = (
      await listDocs('Card Equipment Assignment', { equipment: recordName.value }, '', 0, 50)
    ).rows
  } catch {
    assignmentForm.value = null
    assignments.value = null
  }
}

async function load() {
  error.value = ''
  try {
    form.value = await getDocForm(doctype)
    if (isNew.value) {
      if (!form.value.create) return router.replace({ name: 'Equipment' })
      const equipment =
        typeof route.query.equipment === 'string' ? route.query.equipment : undefined
      doc.value = newValues(form.value, equipment ? { equipment } : {})
      return
    }
    fill(await getDoc(doctype, recordName.value))
    if (doctype === 'Card Equipment') await loadAssignments()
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

const viewRoute = (name: string) =>
  doctype === 'Card Equipment'
    ? { name: 'EquipmentView', params: { name } }
    : { name: 'AssignmentView', params: { name } }

const save = () =>
  run(async () => {
    const result = await saveDoc(doctype, savePayload(form.value!, doc.value, stored.value))
    notes.value = result.messages
    const created = isNew.value
    // the record exists now: a second Save updates it, whatever the router does next
    isNew.value = false
    recordName.value = result.name
    fill(await getDoc(doctype, result.name))
    if (doctype === 'Card Equipment') await loadAssignments()
    if (created) await router.replace(viewRoute(result.name))
  })
const remove = () =>
  run(async () => {
    // a deleted assignment goes back to its machine
    const machine =
      doctype === 'Card Equipment Assignment' ? String(doc.value.equipment || '') : ''
    await deleteDoc(doctype, recordName.value)
    confirmDelete.value = false
    await router.replace(
      machine ? { name: 'EquipmentView', params: { name: machine } } : { name: 'Equipment' },
    )
  })
const reload = async () => {
  fill(await getDoc(doctype, recordName.value))
  await loadAssignments()
}
</script>

<template>
  <TopBar :title="title" back />
  <div class="p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!form || (!isNew && !stored.name)" />
    <div v-else class="gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_20rem]" data-testid="doc-editor">
      <aside class="mb-4 space-y-3 lg:order-2 lg:mb-0 lg:self-start">
        <p
          v-for="a in alerts"
          :key="a.field"
          class="rounded-card border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          data-testid="expiry-alert"
        >
          {{ fieldOf(form, a.field)?.label }}:
          {{
            a.days < 0
              ? __('expired', [], 'Card Mobile')
              : __('expires in {0} days', [a.days], 'Card Mobile')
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
            v-if="!isNew && canDelete"
            variant="ghost"
            theme="red"
            class="h-11"
            icon-left="lucide-trash-2"
            :label="__('Delete', [], 'Card Mobile')"
            data-testid="delete"
            @click="confirmDelete = true"
          />
        </div>

        <section
          v-if="doctype === 'Card Equipment' && assignments"
          class="space-y-2"
          data-testid="assignments"
        >
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-headline-sm font-semibold">
              {{ __('Assignments', [], 'Card Mobile') }}
            </h2>
            <Button
              v-if="assignmentForm?.create && !isNew"
              variant="subtle"
              icon-left="lucide-plus"
              :label="__('New assignment', [], 'Card Mobile')"
              :route="{ name: 'AssignmentNew', query: { equipment: recordName } }"
            />
          </div>
          <p v-if="!assignments.length" class="rounded-card bg-card-section p-3 text-ink-gray-6">
            {{ __('No assignments.', [], 'Card Mobile') }}
          </p>
          <ul v-else class="divide-y divide-card-line card-surface">
            <li v-for="a in assignments" :key="a.name">
              <RouterLink
                :to="{ name: 'AssignmentView', params: { name: a.name } }"
                class="press flex min-h-14 flex-col justify-center px-3 py-2"
              >
                <span class="font-medium" dir="auto">{{ a.project }}</span>
                <span class="text-sm text-ink-gray-5">
                  {{ a.from_date }} → {{ a.to_date || '…' }}
                  <span v-if="a.status"> · {{ __(String(a.status)) }}</span>
                </span>
              </RouterLink>
            </li>
          </ul>
        </section>
      </aside>

      <main class="min-w-0 space-y-4 lg:order-1">
        <UnitActions
          v-if="
            doctype === 'Card Equipment' && !isNew && doc.is_unit && componentsWritable && editable
          "
          :unit="recordName"
          :components="components"
          @done="reload"
        />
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
    :open="confirmDelete"
    :title="__('Delete this record?', [], 'Card Mobile')"
    :confirm-label="__('Delete', [], 'Card Mobile')"
    danger
    :busy="busy"
    @update:open="confirmDelete = $event"
    @confirm="remove"
  />
</template>
