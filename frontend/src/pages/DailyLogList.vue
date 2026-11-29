<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import DailyLogBadge from '../components/DailyLogBadge.vue'
import { errorText, listMyLogs, type DailyLogSummary } from '../data/dailyLog'
import { isReviewer, logsToReview } from '../data/dailyLogReview'
import { getSessionContext } from '../data/session'
import { errorKind, type StateKind } from '../data/states'

// FR-150: the daily logs the signed-in user created (drafts and submitted; cancelled ones are
// replaced by their amendment). The server lists only what the user may read.
// Issue #359: a reviewer also sees the logs waiting for his own action, whoever entered them (the
// same set as the home count), under a second tab of this list.
const route = useRoute()
const logs = ref<DailyLogSummary[] | null>(null)
const error = ref('')
const kind = ref<StateKind>('error')
const reviewer = ref(false)
const tab = ref<'mine' | 'review'>('mine')

function pick(next: 'mine' | 'review') {
  tab.value = next
  load()
}

let asked = 0

async function load() {
  const mine = ++asked
  error.value = ''
  logs.value = null
  try {
    const ctx = await getSessionContext()
    reviewer.value = isReviewer(ctx?.roles)
    const rows =
      tab.value === 'review' ? (await logsToReview()).rows : ctx ? await listMyLogs(ctx.user) : []
    // a reply for a tab that is no longer shown is dropped
    if (mine === asked) logs.value = rows
  } catch (e) {
    if (mine === asked) {
      error.value = errorText(e)
      kind.value = errorKind(e)
    }
  }
}
load()
</script>

<template>
  <TopBar :title="__('My daily logs')" />
  <div class="space-y-3 p-4">
    <p
      v-if="route.query.submitted"
      class="rounded-control border border-status-ok-line bg-status-ok-bg p-3 text-status-ok-fg"
      role="status"
    >
      {{ __('Your daily log was sent to the supervisor.') }}
    </p>
    <Button
      class="h-12 w-full"
      size="lg"
      variant="solid"
      theme="blue"
      icon-left="lucide-circle-plus"
      :label="__('New daily log')"
      :route="{ name: 'DailyLogNew' }"
    />
    <div v-if="reviewer" class="grid grid-cols-2 gap-2" role="tablist" data-testid="tabs">
      <Button
        :variant="tab === 'mine' ? 'solid' : 'subtle'"
        :theme="tab === 'mine' ? 'blue' : 'gray'"
        :label="__('My daily logs')"
        data-tab="mine"
        @click="pick('mine')"
      />
      <Button
        :variant="tab === 'review' ? 'solid' : 'subtle'"
        :theme="tab === 'review' ? 'blue' : 'gray'"
        :label="__('To review', [], 'Card Mobile')"
        data-tab="review"
        @click="pick('review')"
      />
    </div>
    <SkeletonRows v-if="!logs && !error" />
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load" />
    <StateView
      v-else-if="logs && !logs.length"
      kind="empty"
      :title="tab === 'review' ? __('No daily logs to review.') : __('No daily logs yet.')"
    />
    <RouterLink
      v-for="(log, i) in logs ?? []"
      :key="log.name"
      :to="{ name: 'DailyLogView', params: { name: log.name } }"
      class="press rise flex min-h-[3.5rem] items-center justify-between gap-3 card-surface p-4"
      :style="{ '--i': i }"
      data-testid="daily-log"
    >
      <div class="min-w-0">
        <p class="truncate font-medium">{{ log.project }}</p>
        <p class="text-xs text-ink-gray-5">
          <bdi dir="ltr" class="tabular-nums">{{ log.log_date }}</bdi> ·
          <bdi class="whitespace-nowrap">{{ log.name }}</bdi>
        </p>
      </div>
      <span class="flex shrink-0 items-center gap-2">
        <DailyLogBadge :log="log" :correction-due="log.correction_due" />
        <span
          class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
          aria-hidden="true"
        />
      </span>
    </RouterLink>
  </div>
</template>
