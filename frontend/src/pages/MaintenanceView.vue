<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Button, ErrorMessage, FormControl, LoadingIndicator } from 'frappe-ui'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import {
  CLOSED,
  getMaintenance,
  setMaintenanceStatus,
  STEP_LABELS,
  type MaintenanceDetail,
  type MaintenanceStatus,
} from '../data/maintenance'
import { formatHours } from '../data/management'
import { ownParam } from '../data/routeGuard'
import { __ } from '../i18n'

// Issue #362: one maintenance report with who and when of each step. The server says which steps this
// user may take (`actions`) and checks the order and the role again when the step is saved.
const route = useRoute()
const doc = ref<MaintenanceDetail | null>(null)
const error = ref('')
const busy = ref<MaintenanceStatus | null>(null)
const notes = ref('')

const name = () => ownParam(route, 'MaintenanceView', 'name')

async function load() {
  const current = name()
  if (!current) return
  error.value = ''
  try {
    doc.value = await getMaintenance(current)
  } catch (e) {
    error.value = errorText(e)
  }
}
watch(name, (value, previous) => value && value !== previous && load(), { immediate: true })

async function step(status: MaintenanceStatus) {
  if (!doc.value) return
  error.value = ''
  busy.value = status
  try {
    await setMaintenanceStatus(doc.value.name, status, notes.value)
    notes.value = ''
    await load()
  } catch (e) {
    const message = errorText(e)
    await load()
    error.value = message
  } finally {
    busy.value = null
  }
}

const stamp = (value: string | null) => value?.slice(0, 16) ?? ''
</script>

<template>
  <TopBar :title="doc?.equipment_name || __('Maintenance', [], 'Card Mobile')" back />
  <LoadingIndicator v-if="!doc && !error" class="mx-auto mt-8 size-6" />
  <div class="space-y-4 p-4">
    <ErrorMessage :message="error" data-testid="error" />
    <template v-if="doc">
      <section class="space-y-2 card-surface p-4" data-testid="detail">
        <div class="flex items-center justify-between gap-2">
          <p class="font-medium">{{ __(doc.maintenance_type, [], 'Card Mobile') }}</p>
          <StatusBadge :status="doc.status" />
        </div>
        <p class="whitespace-pre-line">{{ doc.description }}</p>
        <p v-if="doc.machine_stopped" class="text-sm text-status-bad-fg">
          {{ __('Machine stopped', [], 'Card Mobile') }}
        </p>
        <p v-if="doc.hours_at_report" class="text-sm text-ink-gray-5 tabular-nums">
          {{ __('{0} h', [formatHours(doc.hours_at_report)], 'Card Mobile') }}
        </p>
      </section>

      <ol class="space-y-2 text-sm" data-testid="history">
        <li>
          {{ __('Reported', [], 'Card Mobile') }} ·
          <bdi dir="ltr" class="tabular-nums">{{ stamp(doc.reported_on) }}</bdi>
          · {{ doc.reported_by_name }}
        </li>
        <li v-if="doc.repair_started_on">
          {{ __('Under repair', [], 'Card Mobile') }} ·
          <bdi dir="ltr" class="tabular-nums">{{ stamp(doc.repair_started_on) }}</bdi>
          · {{ doc.repair_started_by_name }}
        </li>
        <li v-if="doc.closed_on">
          {{ __('Closed', [], 'Card Mobile') }} ·
          <bdi dir="ltr" class="tabular-nums">{{ stamp(doc.closed_on) }}</bdi>
          · {{ doc.closed_by_name }}
        </li>
      </ol>
      <p v-if="doc.closing_notes" class="card-surface p-3 text-sm" data-testid="closing-notes">
        {{ doc.closing_notes }}
      </p>

      <FormControl
        v-if="doc.actions.includes(CLOSED)"
        v-model="notes"
        type="textarea"
        :rows="2"
        :label="__('Closing notes', [], 'Card Mobile')"
        data-testid="notes"
      />
      <Button
        v-for="action in doc.actions"
        :key="action"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        :loading="busy === action"
        :label="__(STEP_LABELS[action], [], 'Card Mobile')"
        :data-action="action"
        @click="step(action)"
      />
    </template>
  </div>
</template>
