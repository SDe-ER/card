<script setup lang="ts">
import { computed } from 'vue'
import { __ } from '../i18n'
import type { StateKind } from '../data/states'

// The shared empty, offline, error and locked-period states (Stitch card_19). The loading state is
// SkeletonRows. `message` replaces the default text (an error keeps the server's own words).
const props = defineProps<{ kind: StateKind; title?: string; message?: string; retry?: boolean }>()
defineEmits<{ retry: [] }>()

const LOOK: Record<StateKind, { icon: string; box: string }> = {
  empty: {
    icon: 'lucide-inbox',
    box: 'border-card-line bg-card-section text-card-ink',
  },
  offline: {
    icon: 'lucide-wifi-off',
    box: 'border-status-warn-line bg-status-warn-bg text-status-warn-fg',
  },
  error: {
    icon: 'lucide-circle-alert',
    box: 'border-status-bad-line bg-status-bad-bg text-status-bad-fg',
  },
  locked: {
    icon: 'lucide-lock',
    box: 'border-status-off-line bg-status-off-bg text-status-off-fg',
  },
}

const look = computed(() => LOOK[props.kind])
const heading = computed(
  () =>
    props.title ||
    {
      empty: __('Nothing here yet', [], 'Card Mobile'),
      offline: __('You are offline', [], 'Card Mobile'),
      error: __('Something went wrong', [], 'Card Mobile'),
      locked: __('This period is locked', [], 'Card Mobile'),
    }[props.kind],
)
const body = computed(
  () =>
    props.message ||
    {
      empty: '',
      offline: __('Check the connection and try again.', [], 'Card Mobile'),
      error: __('Try again in a moment.', [], 'Card Mobile'),
      locked: __('The accounting period is closed, so this cannot be changed.', [], 'Card Mobile'),
    }[props.kind],
)
</script>

<template>
  <div
    class="fade-in flex flex-col items-center gap-2 rounded-card border p-6 text-center"
    :class="look.box"
    :role="kind === 'error' ? 'alert' : 'status'"
    :data-state-kind="kind"
    :data-testid="kind === 'error' ? 'error' : 'state'"
  >
    <span :class="look.icon" class="size-8" aria-hidden="true" />
    <p class="text-headline-sm font-semibold">{{ heading }}</p>
    <p v-if="body" class="text-body-md">{{ body }}</p>
    <button
      v-if="retry"
      type="button"
      class="press mt-2 min-h-11 rounded-control bg-card-accent-strong px-5 text-body-md font-medium text-card-on-accent"
      data-testid="retry"
      @click="$emit('retry')"
    >
      {{ __('Try again', [], 'Card Mobile') }}
    </button>
  </div>
</template>
