<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { BottomSheet, Button, ErrorMessage, FormControl } from 'frappe-ui'
import { errorText, isStale, type DailyLog } from '../data/dailyLog'
import {
  isReviewer,
  returnNeedsReason,
  reviewActions,
  reviewLog,
  type ReviewAction,
} from '../data/dailyLogReview'
import { __ } from '../i18n'

// Issue #359: approve, verify or return a submitted daily log from the phone. Which buttons show
// comes from the server (get_review_actions); saving runs the same rules again (card/daily_log.py),
// so a refusal is shown as the server's message. A return needs a reason, which goes back to the
// operator in the returned-correction flow of FR-150.
const props = defineProps<{ log: DailyLog; roles: string[] }>()
const emit = defineEmits<{ reload: [] }>()

const actions = ref<ReviewAction[]>([])
const busy = ref<ReviewAction | null>(null)
const error = ref('')
const sheet = ref(false)
const reason = ref('')

const visible = computed(
  () => isReviewer(props.roles) && props.log.docstatus === 1 && actions.value.length > 0,
)

// the buttons follow the log: after an approval or a return the log is read again and the offer is asked again
let asked = 0
watch(
  () => [props.log.name, props.log.modified, props.log.approval_status, props.log.docstatus],
  async () => {
    const mine = ++asked
    actions.value = []
    if (!isReviewer(props.roles) || props.log.docstatus !== 1) return
    // a failed hint only hides the buttons; the Desk link stays
    const offered = await reviewActions(props.log.name).catch(() => [])
    if (mine === asked) actions.value = offered
  },
  { immediate: true },
)

async function run(action: ReviewAction) {
  if (action === 'return' && returnNeedsReason(reason.value)) {
    error.value = __('Enter the reason for returning the daily log.')
    return
  }
  error.value = ''
  busy.value = action
  try {
    await reviewLog(props.log, action, reason.value)
    sheet.value = false
    reason.value = ''
    emit('reload')
  } catch (e) {
    error.value = isStale(e)
      ? __('This daily log was changed meanwhile. Reload it to see the latest version.')
      : errorText(e)
    if (isStale(e)) emit('reload')
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div v-if="visible" class="space-y-3" data-testid="review">
    <Button
      v-if="actions.includes('approve')"
      class="h-12 w-full"
      size="lg"
      variant="solid"
      theme="blue"
      icon-left="lucide-check"
      :loading="busy === 'approve'"
      :label="__('Approve', [], 'Card Mobile')"
      data-action="approve"
      @click="run('approve')"
    />
    <Button
      v-if="actions.includes('verify')"
      class="h-12 w-full"
      size="lg"
      variant="solid"
      theme="blue"
      icon-left="lucide-check"
      :loading="busy === 'verify'"
      :label="__('Verify', [], 'Card Mobile')"
      data-action="verify"
      @click="run('verify')"
    />
    <Button
      v-if="actions.includes('return')"
      class="h-12 w-full"
      size="lg"
      theme="red"
      icon-left="lucide-undo-2"
      :label="__('Return for correction')"
      data-action="return"
      @click="sheet = true"
    />
  </div>
  <!-- outside the buttons: a stale save reloads the log and may leave no action, the message must stay -->
  <ErrorMessage v-if="!sheet" :message="error" data-testid="review-error" />

  <BottomSheet v-model:open="sheet" :title="__('Return for correction')">
    <form class="space-y-4 p-4" data-testid="return-sheet" @submit.prevent="run('return')">
      <FormControl
        v-model="reason"
        type="textarea"
        :label="__('Reason for returning')"
        :rows="3"
        maxlength="500"
        required
        data-testid="return-reason-input"
      />
      <ErrorMessage :message="error" data-testid="review-error" />
      <Button
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="red"
        type="submit"
        :loading="busy === 'return'"
        :label="__('Return to the operator')"
        data-action="confirm-return"
      />
    </form>
  </BottomSheet>
</template>
