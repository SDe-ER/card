<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import { errorText } from '../data/dailyLog'
import { __ } from '../i18n'
import {
  billingCustomer,
  needs,
  recordFinancialDecision,
  type DecisionInput,
} from '../data/transport'

// Desk's "Record financial decision" of an Accounts Manager for a submitted transport whose cost the customer or the
// equipment supplier bears. It calls the same server method as the Desk button, which checks the role, the record,
// the company, the separation of duties (never the creator, editor or submitter) and the decision against the cost
// bearer. The decision is only recorded here: customer billing, supplier recovery and absorption postings stay
// disabled (AGENTS.md section 6). Attached billing documents are added in Desk.
const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{
  transport: string
  decisions: string[]
}>()
const emit = defineEmits<{ done: [] }>()

const decision = ref('')
const note = ref('')
const customer = ref('')
const project = ref<string | null>(null)
const amount = ref('')
const mode = ref('Monthly invoice')
const reference = ref('')
const absorption = ref('')
const recoveryMode = ref('')
const recoveryAmount = ref('')
const confirmed = ref(false)
const busy = ref(false)
const problem = ref('')

const want = computed(() => needs(decision.value))
const decisionOptions = computed(() => props.decisions.map((d) => ({ label: __(d), value: d })))
// the methods of Desk's dialog; a separate invoice needs an attached authorization document, which stays in Desk
const BILLING_MODES = ['Monthly invoice']
const RECOVERY_MODES = ['Deduct from monthly dues', 'Adjustment document']
const modeOptions = (list: string[]) => list.map((o) => ({ label: o ? __(o) : '', value: o }))

watch(open, async (now) => {
  if (!now) return
  decision.value = props.decisions[0] ?? ''
  note.value = customer.value = amount.value = reference.value = ''
  mode.value = 'Monthly invoice'
  absorption.value = recoveryAmount.value = ''
  recoveryMode.value = 'Deduct from monthly dues'
  project.value = null
  confirmed.value = false
  problem.value = ''
  // the destination project that names a customer is suggested, as on Desk; the accountant confirms it
  try {
    const suggestion = await billingCustomer(props.transport)
    if (suggestion.customer) customer.value = suggestion.customer
    if (suggestion.project) project.value = suggestion.project
  } catch {
    // no suggestion: the accountant types them
  }
})

async function save() {
  busy.value = true
  problem.value = ''
  const input: DecisionInput = { decision: decision.value, note: note.value.trim() || undefined }
  if (want.value.billing) {
    Object.assign(input, {
      customer: customer.value || undefined,
      billing_project: project.value || undefined,
      billing_amount: Number(amount.value) || 0,
      billing_mode: mode.value || undefined,
      billing_reference: reference.value.trim() || undefined,
      confirmed: confirmed.value ? 1 : 0,
    })
  } else if (want.value.absorption) {
    input.absorption_reason = absorption.value.trim() || undefined
  } else if (want.value.recovery) {
    input.recovery_mode = recoveryMode.value || undefined
    input.recovery_amount = Number(recoveryAmount.value) || 0
  }
  try {
    await recordFinancialDecision(props.transport, input)
    open.value = false
    emit('done')
  } catch (e) {
    problem.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:open="open"
    :title="__('Record financial decision', [], 'Card Mobile')"
    size="md"
  >
    <div class="space-y-3" data-testid="decision-form">
      <FormControl
        v-model="decision"
        type="select"
        size="md"
        :options="decisionOptions"
        :label="__('Decision', [], 'Card Mobile')"
      />
      <template v-if="want.billing">
        <FormControl
          v-model="customer"
          type="text"
          size="md"
          :label="__('Customer', [], 'Card Mobile')"
        />
        <FormControl
          v-model="project"
          type="text"
          size="md"
          :label="__('Billing project', [], 'Card Mobile')"
        />
        <FormControl
          v-model="amount"
          type="number"
          size="md"
          step="any"
          inputmode="decimal"
          :label="__('Billing amount', [], 'Card Mobile')"
        />
        <FormControl
          v-model="mode"
          type="select"
          size="md"
          :options="modeOptions(BILLING_MODES)"
          :label="__('Billing mode', [], 'Card Mobile')"
        />
        <FormControl
          v-model="reference"
          type="text"
          size="md"
          :label="__('Authorization reference', [], 'Card Mobile')"
        />
        <FormControl
          v-model="confirmed"
          type="checkbox"
          :label="__('I confirm the customer and the billing project', [], 'Card Mobile')"
        />
      </template>
      <FormControl
        v-else-if="want.absorption"
        v-model="absorption"
        type="textarea"
        :label="__('Why the company absorbs the cost', [], 'Card Mobile')"
      />
      <template v-else-if="want.recovery">
        <FormControl
          v-model="recoveryMode"
          type="select"
          size="md"
          :options="modeOptions(RECOVERY_MODES)"
          :label="__('How the cost is recovered', [], 'Card Mobile')"
        />
        <FormControl
          v-model="recoveryAmount"
          type="number"
          size="md"
          step="any"
          inputmode="decimal"
          :label="__('Amount recovered', [], 'Card Mobile')"
        />
      </template>
      <FormControl v-model="note" type="textarea" :label="__('Note', [], 'Card Mobile')" />
      <p
        v-if="problem"
        class="text-sm text-status-bad-fg"
        role="alert"
        data-testid="decision-problem"
      >
        {{ problem }}
      </p>
    </div>
    <template #actions>
      <div class="flex w-full justify-end gap-2">
        <Button variant="subtle" :label="__('Close', [], 'Card Mobile')" @click="open = false" />
        <Button
          variant="solid"
          theme="blue"
          :loading="busy"
          :disabled="!decision"
          :label="__('Record', [], 'Card Mobile')"
          data-testid="decision-save"
          @click="save"
        />
      </div>
    </template>
  </Dialog>
</template>
