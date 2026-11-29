<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl, LoadingIndicator, TextInput } from 'frappe-ui'
import TopBar from '../components/TopBar.vue'
import DailyLogRowFields from '../components/DailyLogRowFields.vue'
import {
  createLog,
  draftFrom,
  errorText,
  getLog,
  invalidRows,
  isStale,
  machinesOn,
  newRow,
  projectOptions,
  stopReasonLabel,
  stopReasons,
  today,
  updateLog,
  type DailyLog,
  type DraftLog,
  type LogMachine,
  type StopReason,
} from '../data/dailyLog'
import {
  entryEquipment,
  entryProjects,
  isReviewer,
  machineOf,
  type EntryProject,
} from '../data/dailyLogReview'
import { getPortal } from '../data/needs'
import { getSessionContext } from '../data/session'
import { __ } from '../i18n'

// FR-150: create a daily log, or edit a draft one. Only the operator's entries are sent; the
// server checks the company, the project, each equipment's assignment that day and the hours.
// Issue #359: a reviewer picks any project and any equipment of his scope; the machines come from
// the server per project and by search, and the company is the project's.
const route = useRoute()
const router = useRouter()
// fixed when the page opens: the global route changes before this page has left the screen
const editing = ref(route.name === 'DailyLogEdit')

const loaded = ref(false)
const error = ref('')
const saving = ref(false)
const company = ref('')
const machines = ref<LogMachine[]>([])
const reviewer = ref(false)
const entryList = ref<EntryProject[]>([])
const search = ref('')
// a failed search has its own message: the next search clears it, the form error is not touched
const searchError = ref('')
const found = ref<LogMachine[]>([])
// the server cut a list (a very large fleet): say so
const truncated = ref(false)
// only the newest project or search reply is used (a slower older one is dropped)
let projectAsk = 0
let searchAsk = 0
const reasons = ref<StopReason[] | null>(null)
const stored = ref<DailyLog | null>(null)
const draft = ref<DraftLog>({ project: '', log_date: today(), notes: '', rows: [] })
const adding = ref('')
// a refused save over a newer version, and stop reasons that could not be read (not a refusal)
const stale = ref(false)
const reasonsFailed = ref(false)

const locked = computed(() => !!stored.value && stored.value.docstatus !== 0)

async function load() {
  error.value = ''
  try {
    const [ctx, portal] = await Promise.all([getSessionContext(), getPortal()])
    machines.value = portal.machines
    reviewer.value = isReviewer(ctx?.roles)
    if (reviewer.value && !editing.value) {
      const projects = await entryProjects()
      entryList.value = projects.rows
      truncated.value = projects.truncated
      machines.value = []
    }
    if (editing.value) {
      stored.value = await getLog(String(route.params.name))
      company.value = stored.value.company
      // a reviewer editing a draft sees its own project selected
      if (reviewer.value) entryList.value = [{ project: stored.value.project, company: stored.value.company }]
      draft.value = draftFrom(stored.value)
    } else {
      company.value = reviewer.value ? '' : ctx?.employee?.company || ''
      const projects = reviewer.value ? entryOptions() : projectOptions(portal.machines)
      if (projects.length === 1) draft.value.project = projects[0].value
    }
    await loadReasons()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loaded.value = true
  }
}
load()

// null when the server refuses them (an operator): no picker. Any other failure is said, and the
// hours can still be saved (a stored reason is kept as it is).
async function loadReasons() {
  reasonsFailed.value = false
  reasons.value = null
  if (!company.value) return
  try {
    reasons.value = await stopReasons(company.value)
  } catch {
    reasonsFailed.value = true
  }
}

// after a refused stale save: the latest stored log replaces the screen (unsaved changes are lost)
async function reload() {
  if (!stored.value) return
  error.value = ''
  try {
    stored.value = await getLog(stored.value.name)
    draft.value = draftFrom(stored.value)
    stale.value = false
  } catch (e) {
    error.value = errorText(e)
  }
}

function entryOptions() {
  return entryList.value.map((e) => ({ label: e.project, value: e.project }))
}

// a new log lists every machine of the chosen project; the operator removes the ones that did not work
watch(
  () => draft.value.project,
  async (project, previous) => {
    if (editing.value || project === previous) return
    if (!reviewer.value) {
      draft.value.rows = project ? machinesOn(project, machines.value).map(newRow) : []
      return
    }
    error.value = ''
    const asked = ++projectAsk
    company.value = entryList.value.find((e) => e.project === project)?.company || ''
    try {
      const answer = project ? await entryEquipment({ project }) : { rows: [], truncated: false }
      if (asked !== projectAsk || draft.value.project !== project) return
      machines.value = answer.rows.map(machineOf)
      truncated.value = answer.truncated
      draft.value.rows = machines.value.map(newRow)
    } catch (e) {
      if (asked === projectAsk) error.value = errorText(e)
    }
  },
)

// a reviewer finds any machine of his scope by name or code (server-side search)
let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(search, (txt) => {
  clearTimeout(searchTimer)
  searchError.value = ''
  if (!reviewer.value || !txt.trim()) {
    found.value = []
    return
  }
  const asked = ++searchAsk
  searchTimer = setTimeout(async () => {
    try {
      const answer = await entryEquipment({ txt: txt.trim() })
      if (asked === searchAsk) {
        found.value = answer.rows.map(machineOf)
        searchError.value = ''
      }
    } catch (e) {
      if (asked === searchAsk) searchError.value = errorText(e)
    }
  }, 300)
})

const projects = computed(() =>
  reviewer.value
    ? entryOptions()
    : projectOptions(machines.value, stored.value?.project),
)
const addable = computed(() => {
  const listed = new Set(draft.value.rows.map((r) => r.equipment))
  const pool = reviewer.value ? found.value : machinesOn(draft.value.project, machines.value)
  return pool
    .filter((m) => !listed.has(m.name))
    .map((m) => ({ label: m.equipment_name || m.name, value: m.name }))
})

function addMachine() {
  const machine = [...machines.value, ...found.value].find((m) => m.name === adding.value)
  if (machine) draft.value.rows.push(newRow(machine))
  adding.value = ''
}

function rowLabel(i: number) {
  const row = draft.value.rows[i]
  return row.equipment_name || row.equipment
}

async function save() {
  error.value = ''
  stale.value = false
  if (!company.value) {
    error.value = reviewer.value
      ? __('Choose a project.')
      : __('Your account is not linked to an employee of a company.')
    return
  }
  if (!draft.value.project || !draft.value.log_date) {
    error.value = __('Choose the project and the date.')
    return
  }
  if (!draft.value.rows.length) {
    error.value = __('Add at least one equipment row to the daily log.')
    return
  }
  const invalid = invalidRows(draft.value.rows)
  if (invalid.length) {
    error.value = __('Row {0}: hours cannot be negative or exceed 24 hours together.', [
      invalid.join(', '),
    ])
    return
  }
  saving.value = true
  try {
    const saved = stored.value
      ? await updateLog(stored.value, draft.value)
      : await createLog(company.value, draft.value)
    router.replace({ name: 'DailyLogView', params: { name: saved.name }, query: { saved: '1' } })
  } catch (e) {
    stale.value = isStale(e)
    error.value = stale.value ? '' : errorText(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <TopBar :title="editing ? __('Edit daily log') : __('New daily log')" back />
  <LoadingIndicator v-if="!loaded" class="mx-auto mt-8 size-6" />
  <template v-else>
    <div
      v-if="locked"
      data-testid="locked"
      class="m-4 space-y-3 rounded-card bg-card-section p-4 text-ink-gray-6"
    >
      <p>{{ __('This daily log was sent to the supervisor; it can no longer be edited.') }}</p>
      <Button
        :label="__('View daily log')"
        :route="{ name: 'DailyLogView', params: { name: stored?.name } }"
      />
    </div>
    <ErrorMessage
      v-else-if="!editing && !stored && !reviewer && error && !machines.length"
      class="m-4"
      :message="error"
    />
    <p
      v-else-if="!editing && !reviewer && !machines.length"
      class="m-4 rounded-card bg-card-section p-4 text-ink-gray-6"
    >
      {{ __('No equipment is assigned to you this month.') }}
    </p>
    <ErrorMessage v-else-if="editing && !stored" class="m-4" :message="error" />
    <form v-else class="space-y-5 p-4" autocomplete="off" @submit.prevent="save">
      <div class="space-y-1.5">
        <label for="log-date" class="block text-xs text-ink-gray-5">{{
          __('Daily log date')
        }}</label>
        <TextInput
          id="log-date"
          v-model="draft.log_date"
          type="date"
          size="lg"
          :max="today()"
          required
          data-testid="log-date"
        />
      </div>
      <FormControl
        v-model="draft.project"
        type="select"
        size="lg"
        :label="__('Project', [], 'Card Mobile')"
        :options="projects"
        :placeholder="__('Project', [], 'Card Mobile')"
        :disabled="editing"
        required
      />

      <DailyLogRowFields
        v-for="(row, i) in draft.rows"
        :key="row.name || row.equipment"
        v-model="draft.rows[i]"
        :index="i"
        :label="rowLabel(i)"
        :reasons="reasons"
        :reason-label="stopReasonLabel(row.stop_reason, reasons)"
        :removable="draft.rows.length > 1"
        @remove="draft.rows.splice(i, 1)"
      />

      <FormControl
        v-if="reviewer && draft.project"
        v-model="search"
        type="text"
        size="lg"
        :label="__('Find equipment')"
        :placeholder="__('Name or code', [], 'Card Mobile')"
        data-testid="equipment-search"
      />
      <ErrorMessage :message="searchError" data-testid="search-error" />
      <p v-if="truncated" class="text-sm text-ink-gray-5" data-testid="truncated">
        {{ __('Only the first rows are shown.', [], 'Card Mobile') }}
      </p>
      <div v-if="addable.length" class="flex items-end gap-2">
        <FormControl
          v-model="adding"
          class="flex-1"
          type="select"
          size="lg"
          :label="__('Add equipment')"
          :options="addable"
          :placeholder="__('Equipment', [], 'Card Mobile')"
        />
        <Button
          class="h-10"
          size="lg"
          icon-left="lucide-plus"
          :disabled="!adding"
          :label="__('Add', [], 'Card Mobile')"
          @click="addMachine"
        />
      </div>

      <FormControl
        v-model="draft.notes"
        type="textarea"
        :label="__('Notes', [], 'Card Mobile')"
        :rows="2"
        maxlength="1000"
      />

      <p
        v-if="reasonsFailed"
        class="rounded-control border border-status-warn-line bg-status-warn-bg p-3 text-sm"
        role="status"
        data-testid="reasons-failed"
      >
        {{ __('Stop reasons could not be loaded. You can still save the hours.') }}
      </p>
      <div
        v-if="stale"
        class="space-y-2 rounded-control border border-status-warn-line bg-status-warn-bg p-3 text-sm"
        role="alert"
        data-testid="stale"
      >
        <p>
          {{
            __(
              'This daily log was changed meanwhile. Reload it to see the latest version; your unsaved changes will be lost.',
            )
          }}
        </p>
        <Button
          :label="__('Reload', [], 'Card Mobile')"
          icon-left="lucide-refresh-cw"
          data-action="reload"
          @click="reload"
        />
      </div>
      <ErrorMessage :message="error" data-testid="error" />
      <Button
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        type="submit"
        :loading="saving"
        :label="__('Save draft')"
      />
    </form>
  </template>
</template>
