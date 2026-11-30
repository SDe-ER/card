<script setup lang="ts">
import { computed } from 'vue'
import { formatHours } from '../data/management'
import { hasServiceNumber, serviceTone, type NextService } from '../data/maintenance'
import { __ } from '../i18n'

// Issue #362: the next service of one machine. The server derives every number (card/maintenance_hours.py);
// this card draws them and the warning state inside the remaining-hours window.
const props = defineProps<{ block: NextService }>()

// complete class names, so Tailwind finds them
const TONE_CLASS: Record<string, string> = {
  ok: 'border-status-ok-line bg-status-ok-bg text-status-ok-fg',
  warn: 'border-status-warn-line bg-status-warn-bg text-status-warn-fg',
  bad: 'border-status-bad-line bg-status-bad-bg text-status-bad-fg',
}
const toneClass = computed(
  () =>
    TONE_CLASS[serviceTone(props.block.state)] ??
    'border-card-line bg-card-section text-ink-gray-6',
)
// the server says why there is no number (`reason`); the state alone is the fallback
const message = computed(() => {
  const states: Record<string, string> = {
    not_configured: __('No service interval is set for this machine.', [], 'Card Mobile'),
    no_baseline: __('The last service of this machine is not recorded yet.', [], 'Card Mobile'),
    no_data: __(
      'There are not enough meter readings to work out the next service.',
      [],
      'Card Mobile',
    ),
  }
  const reasons: Record<string, string> = {
    meter_reset: __(
      'The meter was reset after the last service, so the next service cannot be worked out.',
      [],
      'Card Mobile',
    ),
    meter_below_baseline: __(
      'The latest meter reading is below the meter at the last service.',
      [],
      'Card Mobile',
    ),
    no_reading: __('No meter reading is recorded for this machine yet.', [], 'Card Mobile'),
  }
  return (props.block.reason && reasons[props.block.reason]) || states[props.block.state] || ''
})
const headline = computed(() =>
  props.block.state === 'overdue'
    ? __(
        'Service overdue by {0} h',
        [formatHours(-(props.block.remaining_hours ?? 0))],
        'Card Mobile',
      )
    : __(
        '{0} h left to the next service',
        [formatHours(props.block.remaining_hours)],
        'Card Mobile',
      ),
)
</script>

<template>
  <section
    class="space-y-1 rounded-card border p-4"
    :class="toneClass"
    :data-state="block.state"
    data-testid="next-service"
  >
    <p class="text-sm font-medium">{{ __('Next service', [], 'Card Mobile') }}</p>
    <template v-if="hasServiceNumber(block)">
      <p class="text-headline-md font-semibold tabular-nums" data-testid="remaining">
        {{ headline }}
      </p>
      <p class="text-sm tabular-nums">
        <template v-if="block.next_service_hours !== null">
          {{ __('Due at {0} h', [formatHours(block.next_service_hours)], 'Card Mobile') }} ·
        </template>
        {{ __('Every {0} h', [formatHours(block.interval_hours)], 'Card Mobile') }}
      </p>
      <p v-if="block.estimated" class="text-sm" data-testid="estimated">
        {{ __('Estimated from the card hours since the last reading.', [], 'Card Mobile') }}
      </p>
      <p v-else-if="block.basis === 'card_hours'" class="text-sm" data-testid="card-basis">
        {{ __('Counted from the card hours since the last service.', [], 'Card Mobile') }}
      </p>
    </template>
    <p v-else data-testid="next-service-message">{{ message }}</p>
  </section>
</template>
