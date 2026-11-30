<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import {
  cardState,
  formatHours,
  getMyCard,
  monthName,
  pageLang,
  type MyCard,
} from '../data/myCards'
import { ownParam } from '../data/routeGuard'
import { __ } from '../i18n'

// Issue #359: one of the operator's own monthly cards: its period, machine, project and the hours of
// each day. Hours only and read only (DEC-20261128-004); the server answers any other card as refused.
const route = useRoute()
const data = ref<MyCard | null>(null)
const error = ref('')
const lang = pageLang()
const hours = (value: number) => __('{0} hours', [formatHours(value)], 'Card Mobile')

async function load(name: string) {
  error.value = ''
  data.value = null
  try {
    const result = await getMyCard(name)
    // an answer for a card that is no longer shown is dropped
    if (ownParam(route, 'MyCardView', 'name') === name) data.value = result
  } catch (e) {
    if (ownParam(route, 'MyCardView', 'name') === name) error.value = errorText(e)
  }
}
watch(
  () => ownParam(route, 'MyCardView', 'name'),
  (name) => name && load(name),
  { immediate: true },
)
</script>

<template>
  <TopBar :title="__('Monthly card', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <ErrorMessage :message="error" data-testid="error" />
    <Button
      v-if="error"
      class="w-full"
      :label="__('Try again', [], 'Card Mobile')"
      @click="load(String(route.params.name))"
    />
    <SkeletonRows v-if="!data && !error" />
    <template v-if="data">
      <section class="space-y-3 card-surface p-4" data-testid="my-card-detail">
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <p class="truncate font-medium">
              {{ data.card.equipment_name || data.card.equipment }}
            </p>
            <p v-if="data.card.project" class="truncate text-sm text-ink-gray-5">
              {{ data.card.project }}
            </p>
            <p class="text-xs text-ink-gray-5">
              <bdi class="whitespace-nowrap">{{ data.card.name }}</bdi>
            </p>
          </div>
          <StatusBadge :status="cardState(data.card)" />
        </div>
        <dl class="grid grid-cols-2 gap-3 text-sm">
          <div>
            <dt class="text-ink-gray-5">{{ __('Period', [], 'Card Mobile') }}</dt>
            <dd class="font-medium">
              {{ monthName(data.card.month, lang) }} {{ data.card.year }}
            </dd>
          </div>
          <div v-if="data.card.shift">
            <dt class="text-ink-gray-5">{{ __('Shift', [], 'Card Mobile') }}</dt>
            <dd class="font-medium">{{ data.card.shift }}</dd>
          </div>
          <div>
            <dt class="text-ink-gray-5">{{ __('Working days', [], 'Card Mobile') }}</dt>
            <dd class="font-medium tabular-nums" data-testid="working-days">
              {{ data.card.working_days }}
            </dd>
          </div>
          <div>
            <dt class="text-ink-gray-5">{{ __('Total hours', [], 'Card Mobile') }}</dt>
            <dd class="font-medium tabular-nums" data-testid="total-hours">
              <bdi>{{ hours(data.card.total_working_hours) }}</bdi>
            </dd>
          </div>
        </dl>
      </section>

      <section class="space-y-2">
        <h2 class="text-sm font-medium text-ink-gray-5">{{ __('Days', [], 'Card Mobile') }}</h2>
        <p
          v-if="!data.days.length"
          class="rounded-card bg-card-section p-4 text-ink-gray-6"
          data-testid="no-days"
        >
          {{ __('No days on this card.', [], 'Card Mobile') }}
        </p>
        <ul v-else class="divide-y divide-card-line card-surface" data-testid="days">
          <li
            v-for="(day, i) in data.days"
            :key="`${day.operation_date}-${i}`"
            class="flex items-center justify-between gap-3 p-3"
            data-testid="day"
          >
            <div class="min-w-0">
              <p class="tabular-nums">
                <bdi dir="ltr">{{ day.operation_date }}</bdi>
              </p>
              <p v-if="day.day_status" class="truncate text-sm text-ink-gray-5">
                {{ day.day_status }}
              </p>
            </div>
            <div class="shrink-0 text-end tabular-nums">
              <p class="font-medium">
                <bdi>{{ hours(day.working_hours) }}</bdi>
              </p>
              <p v-if="day.stopped_hours" class="text-sm text-ink-gray-5">
                {{ __('Stopped', [], 'Card Mobile') }} <bdi>{{ hours(day.stopped_hours) }}</bdi>
              </p>
            </div>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
