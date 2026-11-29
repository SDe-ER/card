<script setup lang="ts">
import type { HomeContext } from '../data/home'
import CountUp from './CountUp.vue'

// Role-based KPI block of the home (issue #357). It draws only what the server sent: an operator
// gets no `kpis`, and no role receives money (DEC-20261128-004).
defineProps<{ home: HomeContext }>()
</script>

<template>
  <div v-if="home.kpis" class="space-y-5" data-testid="kpis">
    <section class="grid grid-cols-3 gap-2" data-testid="fleet">
      <div class="card-surface rise p-3" :style="{ '--i': 0 }">
        <p class="text-metric font-bold tabular-nums">
          <CountUp :value="home.kpis.equipment.active" />
        </p>
        <p class="text-body-sm text-card-muted">{{ __('Active', [], 'Card Mobile') }}</p>
      </div>
      <div class="card-surface rise p-3" :style="{ '--i': 1 }">
        <p class="text-metric font-bold tabular-nums">
          <CountUp :value="home.kpis.equipment.stopped" />
        </p>
        <p class="text-body-sm text-card-muted">{{ __('Stopped', [], 'Card Mobile') }}</p>
      </div>
      <div class="card-surface rise p-3" :style="{ '--i': 2 }">
        <p class="text-metric font-bold tabular-nums">
          <CountUp :value="home.kpis.equipment.maintenance" />
        </p>
        <p class="text-body-sm text-card-muted">{{ __('In maintenance', [], 'Card Mobile') }}</p>
      </div>
    </section>

    <section class="rise space-y-2" style="--i: 3" data-testid="to-review">
      <h2 class="text-body-md font-semibold text-card-muted">
        {{ __('To review', [], 'Card Mobile') }}
      </h2>
      <div class="divide-y divide-card-line card-surface">
        <div class="flex min-h-11 items-center justify-between p-3">
          <span>{{ __('Equipment requests', [], 'Card Mobile') }}</span>
          <span class="font-medium tabular-nums" data-testid="requests-to-review"
            ><CountUp :value="home.kpis.requests_to_review"
          /></span>
        </div>
        <div class="flex min-h-11 items-center justify-between p-3">
          <span>{{ __('Daily logs') }}</span>
          <span class="font-medium tabular-nums" data-testid="logs-to-review"
            ><CountUp :value="home.kpis.logs_to_review"
          /></span>
        </div>
      </div>
    </section>

    <section
      v-if="home.kpis.alerts.documents_expiring"
      class="flex min-h-11 items-center gap-3 rounded-card border border-status-bad-line bg-status-bad-bg p-3"
      role="alert"
      data-testid="alerts"
    >
      <span class="lucide-triangle-alert size-5 shrink-0 text-status-bad-fg" aria-hidden="true" />
      <span class="grow">{{
        __('Equipment documents expired or expiring soon', [], 'Card Mobile')
      }}</span>
      <!-- no count-up inside the alert: a screen reader would read every step -->
      <span class="font-semibold tabular-nums">{{ home.kpis.alerts.documents_expiring }}</span>
    </section>

    <section
      v-if="home.kpis.fleet_by_project.length"
      class="rise space-y-2"
      style="--i: 4"
      data-testid="by-project"
    >
      <h2 class="text-body-md font-semibold text-card-muted">
        {{ __('Equipment by project', [], 'Card Mobile') }}
      </h2>
      <ul class="divide-y divide-card-line card-surface">
        <li
          v-for="row in home.kpis.fleet_by_project"
          :key="row.project ?? ''"
          class="flex min-h-11 items-center justify-between gap-3 p-3"
        >
          <span class="truncate">{{ row.project || __('No project', [], 'Card Mobile') }}</span>
          <span class="font-medium"><CountUp :value="row.count" /></span>
        </li>
      </ul>
    </section>
  </div>
</template>
