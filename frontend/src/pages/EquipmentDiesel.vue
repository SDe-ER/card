<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Button, Dialog, ErrorMessage, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StatusBadge from '../components/StatusBadge.vue'
import TopBar from '../components/TopBar.vue'
import {
  DEFAULT_WINDOW,
  WINDOWS,
  fillStatus,
  formatDeviation,
  formatLitres,
  getEquipmentDiesel,
  isWarning,
  listEquipmentFills,
  registerDieselFill,
  seesStandard,
  validateFill,
  type DieselFigures,
  type FillRow,
} from '../data/diesel'
import { latestOnly } from '../data/management'
import { __ } from '../i18n'

// Diesel of one machine (issue #361): tank, actual against standard burn, the deviation warning and the
// fill log. The server sends the standard, deviation and warning to a manager only; this page draws only
// what it receives. Recording a fill creates a draft that is approved in CARD Desk.
const route = useRoute()
const equipment = computed(() => String(route.params.name))
const days = ref<number>(DEFAULT_WINDOW)
const figures = ref<DieselFigures | null>(null)
const fills = ref<FillRow[]>([])
const hasMore = ref(false)
const error = ref('')
const loadingMore = ref(false)

const loadFigures = latestOnly((window: number) => getEquipmentDiesel(equipment.value, window), {
  start: () => {
    figures.value = null
    error.value = ''
  },
  ok: (f) => (figures.value = f),
  fail: (message) => (error.value = message),
})

const loadFills = latestOnly((name: string) => listEquipmentFills(name), {
  start: () => (fills.value = []),
  ok: (page) => {
    fills.value = page.rows
    hasMore.value = page.has_more
  },
  fail: (message) => (error.value = message),
})

watch(days, (value) => loadFigures(value), { immediate: true })
watch(equipment, (name) => loadFills(name), { immediate: true })

async function more() {
  loadingMore.value = true
  try {
    const page = await listEquipmentFills(equipment.value, fills.value.length)
    fills.value = [...fills.value, ...page.rows]
    hasMore.value = page.has_more
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loadingMore.value = false
  }
}

// ---- record a fill (managers) ----
const today = new Date().toLocaleDateString('en-CA')
const sheet = ref(false)
const litres = ref('')
const date = ref(today)
const saving = ref(false)
const formError = ref('')
const saved = ref('')

function openSheet() {
  litres.value = ''
  date.value = today
  formError.value = ''
  sheet.value = true
}

async function save() {
  const problem = validateFill(litres.value, date.value, today)
  if (problem) {
    formError.value =
      problem === 'litres'
        ? __('Enter the litres.', [], 'Card Mobile')
        : __('The date cannot be in the future.', [], 'Card Mobile')
    return
  }
  saving.value = true
  formError.value = ''
  try {
    await registerDieselFill(equipment.value, Number(litres.value), date.value)
    sheet.value = false
    saved.value = __('Fill saved as a draft. It waits for approval.', [], 'Card Mobile')
    loadFills(equipment.value)
  } catch (e) {
    formError.value = (e as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <TopBar :title="figures?.equipment_name || __('Diesel', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <ErrorMessage :message="error" />
    <div class="flex gap-2" data-testid="window">
      <button
        v-for="option in WINDOWS"
        :key="option"
        type="button"
        class="min-h-11 flex-1 rounded-full border border-card-line bg-card-surface px-4 text-body-md"
        :class="
          days === option
            ? '!border-card-accent-strong bg-status-info-bg font-medium text-status-info-fg'
            : ''
        "
        @click="days = option"
      >
        {{ __('{0} days', [option], 'Card Mobile') }}
      </button>
    </div>

    <SkeletonRows v-if="!figures && !error" />
    <template v-else-if="figures">
      <section class="card-surface space-y-3 p-4" data-testid="burn">
        <div class="flex items-baseline justify-between">
          <span class="text-sm text-ink-gray-5">{{ __('Machine tank', [], 'Card Mobile') }}</span>
          <span class="font-medium" data-testid="tank">
            {{ formatLitres(figures.tank_capacity) }} {{ __('L', [], 'Card Mobile') }}
          </span>
        </div>
        <div class="flex items-baseline justify-between">
          <span class="text-sm text-ink-gray-5">{{ __('Actual burn', [], 'Card Mobile') }}</span>
          <span class="text-headline-md font-semibold" data-testid="actual">
            <template v-if="figures.actual_lph !== null">
              {{ formatLitres(figures.actual_lph) }} {{ __('L/h', [], 'Card Mobile') }}
            </template>
            <template v-else>-</template>
          </span>
        </div>
        <div v-if="seesStandard(figures)" class="flex items-baseline justify-between">
          <span class="text-sm text-ink-gray-5">{{ __('Standard burn', [], 'Card Mobile') }}</span>
          <span class="font-medium" data-testid="standard">
            <template v-if="figures.standard_lph">
              {{ formatLitres(figures.standard_lph) }} {{ __('L/h', [], 'Card Mobile') }}
            </template>
            <template v-else>{{ __('No standard rate', [], 'Card Mobile') }}</template>
          </span>
        </div>
        <p
          v-if="isWarning(figures)"
          class="flex items-center gap-2 rounded-control border border-status-warn-line bg-status-warn-bg p-3 text-sm text-status-warn-fg"
          data-testid="deviation-warning"
        >
          <span class="lucide-triangle-alert size-5 shrink-0" aria-hidden="true" />
          <span>
            {{ __('Burn is beyond the allowed range', [], 'Card Mobile') }}
            <strong>{{ formatDeviation(figures.deviation_pct) }}</strong>
          </span>
        </p>
        <p
          v-else-if="seesStandard(figures) && figures.deviation_pct != null"
          class="text-sm text-ink-gray-5"
          data-testid="deviation"
        >
          {{ __('Difference from the standard', [], 'Card Mobile') }}
          {{ formatDeviation(figures.deviation_pct) }}
        </p>
        <p
          v-if="figures.state === 'not_enough_data'"
          class="text-sm text-ink-gray-5"
          data-testid="not-enough"
        >
          {{ __('Not enough hours or fills in this period to compare.', [], 'Card Mobile') }}
        </p>
        <p class="text-sm text-ink-gray-5">
          {{ formatLitres(figures.measured_litres) }} {{ __('L', [], 'Card Mobile') }} ·
          {{ formatLitres(figures.hours) }} {{ __('h', [], 'Card Mobile') }}
        </p>
      </section>

      <Button
        v-if="figures.can_register"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        icon-left="lucide-fuel"
        :label="__('Record a fill', [], 'Card Mobile')"
        data-testid="register"
        @click="openSheet"
      />
    </template>
    <p v-if="saved" class="rounded-control bg-card-section p-3 text-sm" data-testid="saved">
      {{ saved }}
    </p>

    <section class="space-y-2">
      <h2 class="text-sm font-medium text-ink-gray-5">{{ __('Fill log', [], 'Card Mobile') }}</h2>
      <p v-if="figures && !fills.length" class="rounded-card bg-card-section p-4 text-ink-gray-6">
        {{ __('No fills recorded.', [], 'Card Mobile') }}
      </p>
      <ul v-else class="divide-y divide-card-line card-surface" data-testid="fills">
        <li v-for="fill in fills" :key="fill.name" class="flex items-center gap-3 p-3">
          <div class="min-w-0 grow">
            <p class="font-medium">{{ fill.date }}</p>
            <p v-if="fill.project" class="truncate text-sm text-ink-gray-5">{{ fill.project }}</p>
          </div>
          <span class="font-medium">
            {{ formatLitres(fill.litres) }} {{ __('L', [], 'Card Mobile') }}
          </span>
          <StatusBadge :status="fillStatus(fill.docstatus)" />
        </li>
      </ul>
      <Button
        v-if="hasMore"
        class="h-11 w-full"
        :loading="loadingMore"
        :label="__('Show more', [], 'Card Mobile')"
        @click="more"
      />
    </section>
  </div>

  <Dialog v-model:open="sheet" :title="__('Record a fill', [], 'Card Mobile')">
    <div class="space-y-3">
      <FormControl
        v-model="litres"
        type="number"
        inputmode="decimal"
        :label="__('Litres', [], 'Card Mobile')"
        data-testid="litres"
      />
      <FormControl
        v-model="date"
        type="date"
        :max="today"
        :label="__('Date', [], 'Card Mobile')"
        data-testid="date"
      />
      <ErrorMessage :message="formError" />
      <Button
        class="h-12 w-full"
        variant="solid"
        theme="blue"
        :loading="saving"
        :label="__('Save as draft', [], 'Card Mobile')"
        data-testid="save"
        @click="save"
      />
    </div>
  </Dialog>
</template>
