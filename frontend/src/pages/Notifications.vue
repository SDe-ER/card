<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { __ } from '../i18n'
import { errorText } from '../data/dailyLog'
import {
  listNotifications,
  markAllRead,
  markRead,
  routeFor,
  unread,
  type NotificationRow,
} from '../data/notifications'
import { errorKind, type StateKind } from '../data/states'

// Issue #360 (Stitch card_17): the user's own in-app notifications, newest first, paged by the server.
// Opening one marks it read on the server and opens its daily log. The server lists and changes the
// signed-in user's own notifications only.
const router = useRouter()
const rows = ref<NotificationRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const unreadOnly = ref(false)
const busy = ref(false)
const tabs = [
  { unreadOnly: false, key: 'all', label: __('All', [], 'Card Mobile') },
  { unreadOnly: true, key: 'unread', label: __('Unread', [], 'Card Mobile') },
]

let asked = 0

async function load(append = false) {
  const mine = ++asked
  error.value = ''
  if (!append) {
    rows.value = null
    hasMore.value = false
  }
  try {
    const last = append ? (rows.value?.[rows.value.length - 1] ?? null) : null
    const page = await listNotifications(
      last && { creation: last.creation, name: last.name },
      unreadOnly.value,
    )
    // a reply for a filter that is no longer shown is dropped
    if (mine !== asked) return
    // the cursor already prevents repeats; the name check is a second guard
    const have = new Set((append ? rows.value : [])?.map((n) => n.name))
    rows.value = append
      ? [...(rows.value ?? []), ...page.rows.filter((n) => !have.has(n.name))]
      : page.rows
    hasMore.value = page.has_more
    unread.value = page.unread
  } catch (e) {
    if (mine !== asked) return
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
}

function pick(next: boolean) {
  unreadOnly.value = next
  load()
}

function open(n: NotificationRow) {
  const target = routeFor(n)
  if (!n.read) {
    n.read = 1
    markRead(n.name).catch(() => (n.read = 0))
  }
  if (target) router.push(target)
}

async function readAll() {
  busy.value = true
  try {
    await markAllRead()
    rows.value?.forEach((n) => (n.read = 1))
    if (unreadOnly.value) await load()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  } finally {
    busy.value = false
  }
}

load()
</script>

<template>
  <TopBar :title="__('Notifications', [], 'Card Mobile')" back />
  <div class="space-y-3 p-4">
    <div class="grid grid-cols-2 gap-2" role="tablist" data-testid="tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        class="min-h-11 rounded-control border text-body-md font-medium"
        :class="
          unreadOnly === tab.unreadOnly
            ? 'border-card-accent-strong bg-card-accent-strong text-card-on-accent'
            : 'border-card-line bg-card-surface text-card-ink'
        "
        :aria-selected="unreadOnly === tab.unreadOnly"
        :data-tab="tab.key"
        @click="pick(tab.unreadOnly)"
      >
        {{ tab.label }}
      </button>
    </div>
    <button
      type="button"
      class="press flex min-h-11 w-full items-center justify-center gap-2 rounded-control border border-card-line bg-card-surface text-body-md font-medium text-card-accent-strong disabled:text-card-muted"
      :disabled="busy || !unread"
      data-testid="mark-all"
      @click="readAll"
    >
      <span class="lucide-check-check size-4" aria-hidden="true" />
      {{ __('Mark all as read', [], 'Card Mobile') }}
    </button>
    <SkeletonRows v-if="!rows && !error" />
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <StateView
      v-else-if="rows && !rows.length"
      kind="empty"
      :title="
        unreadOnly
          ? __('No unread notifications', [], 'Card Mobile')
          : __('No notifications yet', [], 'Card Mobile')
      "
      :message="__('A returned daily log appears here.')"
    />
    <ul
      v-else-if="rows"
      :key="String(unreadOnly)"
      class="fade-in space-y-2"
      data-testid="notifications"
    >
      <li v-for="(n, i) in rows" :key="n.name" class="rise" :style="{ '--i': i }">
        <button
          type="button"
          class="press flex min-h-[4.5rem] w-full items-start gap-3 card-surface p-3 text-start"
          :class="n.read ? '' : '!border-status-info-line bg-status-info-bg'"
          :data-read="n.read"
          data-testid="notification"
          @click="open(n)"
        >
          <!-- fixed lanes: the unread dot, then the icon -->
          <span class="flex size-3 shrink-0 items-center justify-center pt-2" aria-hidden="true">
            <span v-if="!n.read" class="size-2.5 rounded-full bg-card-accent-strong" />
          </span>
          <span
            class="lucide-corner-up-left size-5 shrink-0 text-status-bad-fg rtl:-scale-x-100"
            aria-hidden="true"
          />
          <span class="min-w-0 flex-1 space-y-1">
            <span class="block text-body-md" :class="n.read ? '' : 'font-semibold'">
              <span v-if="!n.read" class="sr-only">{{ __('Unread', [], 'Card Mobile') }}: </span>
              {{ n.subject }}
            </span>
            <span class="block whitespace-pre-line text-body-sm text-card-muted">
              {{ n.description }}
            </span>
            <bdi dir="ltr" class="block text-label-md tabular-nums text-card-muted">
              {{ n.creation.slice(0, 16) }}
            </bdi>
          </span>
        </button>
      </li>
    </ul>
    <button
      v-if="hasMore && !error"
      type="button"
      class="press min-h-11 w-full rounded-control border border-card-line bg-card-surface text-body-md font-medium"
      data-testid="more"
      @click="load(true)"
    >
      {{ __('Load more', [], 'Card Mobile') }}
    </button>
  </div>
</template>
