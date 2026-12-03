<script setup lang="ts">
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import NeedsReviewSheet from '../components/NeedsReviewSheet.vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { deskReviewUrl, requestsToReview, type RequestToReview } from '../data/needsReview'
import { __ } from '../i18n'
import { errorKind, type StateKind } from '../data/states'

// Issue #368: the operators' equipment requests that wait for a reviewer or for the management approval.
// The buttons come from the server (`actions`); the server checks every call again.
const rows = ref<RequestToReview[] | null>(null)
const truncated = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const sheet = ref(false)
const picked = ref<RequestToReview | null>(null)
const mode = ref<'review' | 'approve'>('review')

let asked = 0
async function load() {
  const mine = ++asked
  error.value = ''
  rows.value = null
  try {
    const answer = await requestsToReview()
    if (mine !== asked) return
    rows.value = answer.rows
    truncated.value = answer.truncated
  } catch (e) {
    if (mine !== asked) return
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
}
load()

const deskLinkText = (r: RequestToReview) =>
  r.review?.shared
    ? __('This review covers more than this request. Open it in Desk.')
    : __('Open the review in Desk')

function act(request: RequestToReview, next: 'review' | 'approve') {
  picked.value = request
  mode.value = next
  sheet.value = true
}
</script>

<template>
  <TopBar :title="__('Equipment requests', [], 'Card Mobile')" />
  <div class="space-y-3 p-4">
    <SkeletonRows v-if="!rows && !error" />
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load" />
    <StateView
      v-else-if="rows && !rows.length"
      kind="empty"
      :title="__('No requests to review.')"
    />
    <p v-if="truncated" class="text-sm text-ink-gray-6" role="status">
      {{ __('The list is cut; open the rest in Desk.') }}
    </p>
    <article
      v-for="(r, n) in rows ?? []"
      :key="r.name"
      class="rise space-y-3 card-surface p-4"
      :style="{ '--i': n }"
      data-testid="needs-request"
    >
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <p class="truncate font-medium">{{ r.equipment_name || r.equipment }}</p>
          <p class="truncate text-xs text-ink-gray-5">{{ r.operator_name }} · {{ r.project }}</p>
          <p class="text-xs text-ink-gray-5">
            <bdi class="whitespace-nowrap">{{ r.name }}</bdi> ·
            <bdi dir="ltr" class="tabular-nums">{{ r.request_date }}</bdi>
          </p>
        </div>
        <StatusBadge :status="r.review_status" />
      </div>
      <ul class="space-y-1 text-sm text-ink-gray-7">
        <li v-for="line in r.items" :key="line.name" class="flex justify-between gap-3">
          <span class="min-w-0 truncate">{{ line.description || line.item_code }}</span>
          <span class="shrink-0 tabular-nums">{{ line.qty }}</span>
        </li>
      </ul>
      <Button
        v-if="r.actions.includes('review')"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        icon-left="lucide-clipboard-check"
        :label="__('Review', [], 'Card Mobile')"
        data-action="review"
        @click="act(r, 'review')"
      />
      <Button
        v-if="r.actions.includes('approve')"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        icon-left="lucide-check"
        :label="__('Approve', [], 'Card Mobile')"
        data-action="approve"
        @click="act(r, 'approve')"
      />
      <a
        v-if="r.review && !r.actions.length"
        :href="deskReviewUrl(r.review.name)"
        class="block text-sm text-ink-blue-3 underline"
        data-testid="desk-review-link"
        >{{ deskLinkText(r) }}</a
      >
    </article>
  </div>
  <NeedsReviewSheet
    v-if="picked"
    v-model:open="sheet"
    :request="picked"
    :mode="mode"
    @done="load"
  />
</template>
