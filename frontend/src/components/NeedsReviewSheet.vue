<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { BottomSheet, Button, ErrorMessage, FormControl } from 'frappe-ui'
import { errorText } from '../data/dailyLog'
import {
  approveReview,
  deskReviewUrl,
  rejectedLines,
  rejectNeedsNote,
  reviewRequest,
  type RequestToReview,
} from '../data/needsReview'
import { __ } from '../i18n'

// Issue #368: the action sheet of one request. `review` mode: tick the lines to accept, add a note, accept, or
// reject the whole request (a note is needed). `approve` mode: the management approval of the submitted review
// that holds the request. The server checks the role, the scope and the separation of duties again on every call
// and its refusal is shown as it is. Lines without an Item are matched in Desk, so the review link stays.
const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ request: RequestToReview; mode: 'review' | 'approve' }>()
const emit = defineEmits<{ done: [] }>()

const accepted = ref(new Set<string>())
const note = ref('')
const error = ref('')
const busy = ref<'accept' | 'reject' | 'approve' | null>(null)

// every line starts accepted, as the Desk review does (approved quantity = requested quantity)
watch(
  [open, () => props.request.name],
  ([now]) => {
    if (!now) return
    accepted.value = new Set(props.request.items.map((l) => l.name))
    note.value = ''
    error.value = ''
  },
  { immediate: true },
)

const none = computed(() => accepted.value.size === 0)

function toggle(name: string) {
  const next = new Set(accepted.value)
  if (!next.delete(name)) next.add(name)
  accepted.value = next
}

async function run(kind: 'accept' | 'reject' | 'approve') {
  if (kind === 'reject' && rejectNeedsNote(note.value)) {
    error.value = __('Enter the reason for rejecting the request.')
    return
  }
  error.value = ''
  busy.value = kind
  try {
    if (kind === 'approve') await approveReview(props.request.review?.name ?? '')
    else {
      await reviewRequest(
        props.request.name,
        kind === 'reject' ? 'reject' : 'approve',
        note.value,
        rejectedLines(props.request.items, accepted.value),
      )
    }
    open.value = false
    emit('done')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <BottomSheet
    v-model:open="open"
    :title="
      mode === 'review'
        ? __('Review the request', [], 'Card Mobile')
        : __('Approve the review', [], 'Card Mobile')
    "
  >
    <div class="space-y-4 p-4" data-testid="needs-sheet">
      <p class="text-sm text-ink-gray-6">
        {{ request.equipment_name || request.equipment }} · {{ request.operator_name }} ·
        {{ request.project }}
      </p>

      <ul v-if="mode === 'review'" class="space-y-2" data-testid="lines">
        <li v-for="line in request.items" :key="line.name">
          <label class="flex min-h-11 items-center gap-3">
            <input
              type="checkbox"
              class="size-5"
              :checked="accepted.has(line.name)"
              :data-line="line.name"
              @change="toggle(line.name)"
            />
            <span class="min-w-0 grow truncate">{{ line.description || line.item_code }}</span>
            <span class="shrink-0 tabular-nums">{{ line.qty }}</span>
          </label>
        </li>
      </ul>
      <template v-else>
        <ul class="space-y-2" data-testid="approval-lines">
          <li
            v-for="(line, i) in request.review?.lines ?? []"
            :key="i"
            class="flex items-center justify-between gap-3"
          >
            <span class="min-w-0 grow truncate">{{ line.description || line.item_code }}</span>
            <span class="shrink-0 text-sm tabular-nums">
              {{ line.approved_qty }} / {{ line.requested_qty }} · {{ __(line.route) }}
            </span>
          </li>
        </ul>
        <p class="text-sm" data-testid="approve-hint">
          {{ __('Approve the lines? Tools wait for the store to hand them over.') }}
        </p>
      </template>

      <FormControl
        v-if="mode === 'review'"
        v-model="note"
        type="textarea"
        :label="__('Note', [], 'Card Mobile')"
        :rows="3"
        maxlength="500"
        data-testid="note-input"
      />

      <ErrorMessage :message="error" data-testid="needs-error" />
      <a
        v-if="error && request.review"
        :href="deskReviewUrl(request.review.name)"
        class="block text-sm text-ink-blue-3 underline"
        data-testid="desk-link"
        >{{ __('Open the review in Desk') }}</a
      >

      <template v-if="mode === 'review'">
        <Button
          class="h-12 w-full"
          size="lg"
          variant="solid"
          theme="blue"
          icon-left="lucide-check"
          :loading="busy === 'accept'"
          :disabled="none"
          :label="__('Accept the ticked lines')"
          data-action="accept"
          @click="run('accept')"
        />
        <Button
          class="h-12 w-full"
          size="lg"
          theme="red"
          icon-left="lucide-x"
          :loading="busy === 'reject'"
          :label="__('Reject the request')"
          data-action="reject"
          @click="run('reject')"
        />
      </template>
      <Button
        v-else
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
    </div>
  </BottomSheet>
</template>
