<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl, Switch, TabButtons } from 'frappe-ui'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import {
  descriptionError,
  MAX_DESCRIPTION,
  reportMaintenance,
  type MaintenanceType,
} from '../data/maintenance'
import { __ } from '../i18n'

// Issue #362: report a problem on one machine, in three inputs: the type, what happened and whether the
// machine stopped. The server sets the company, project, reporter, time and engine hours; a second tap
// within ten minutes returns the same report.
const route = useRoute()
const router = useRouter()
const equipment = String(route.params.equipment)
const type = ref<MaintenanceType>('Corrective')
const description = ref('')
const stopped = ref(false)
const error = ref('')
const sending = ref(false)

const types = computed(() => [
  { label: __('Corrective', [], 'Card Mobile'), value: 'Corrective' },
  { label: __('Preventive', [], 'Card Mobile'), value: 'Preventive' },
])

async function send() {
  const problem = descriptionError(description.value)
  if (problem) {
    error.value =
      problem === 'empty'
        ? __('Describe what happened.')
        : __('The text is too long: {0} characters at most.', [MAX_DESCRIPTION])
    return
  }
  error.value = ''
  sending.value = true
  try {
    const sent = await reportMaintenance({
      equipment,
      maintenance_type: type.value,
      description: description.value,
      machine_stopped: stopped.value,
    })
    router.replace({ name: 'MaintenanceView', params: { name: sent.name } })
  } catch (e) {
    error.value = errorText(e)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <TopBar :title="__('Report a problem', [], 'Card Mobile')" back />
  <form class="space-y-5 p-4" autocomplete="off" @submit.prevent="send">
    <TabButtons v-model="type" :options="types" data-testid="type" />
    <FormControl
      v-model="description"
      type="textarea"
      size="lg"
      :rows="4"
      :label="__('What happened', [], 'Card Mobile')"
      :maxlength="MAX_DESCRIPTION"
      required
    />
    <div class="flex min-h-11 items-center justify-between gap-3 card-surface p-3">
      <span>{{ __('Machine stopped', [], 'Card Mobile') }}</span>
      <Switch v-model="stopped" :aria-label="__('Machine stopped', [], 'Card Mobile')" />
    </div>
    <ErrorMessage :message="error" data-testid="error" />
    <Button
      class="h-12 w-full"
      size="lg"
      variant="solid"
      theme="blue"
      type="submit"
      :loading="sending"
      :label="__('Send report', [], 'Card Mobile')"
      data-testid="send"
    />
  </form>
</template>
