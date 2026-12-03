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
  newRequestId,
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
const error = ref('')

// only the newest answer is drawn; a change of machine or window starts a new load
const loadFigures = latestOnly(
  (arg: { name: string; days: number }) => getEquipmentDiesel(arg.name, arg.days),
  {
    start: () => {
      figures.value = null
      error.value = ''
    },
    ok: (f) => (figures.value = f),
    fail: (message) => (error.value = message),
  },
)
watch([equipment, days], ([name, period]) => loadFigures({ name, days: period }), {
  immediate: true,
})

// ---- the fill log: a first page, then "show more"; every load carries a generation, so an older answer never
// replaces a newer one, and "no fills" is said only after a load that succeeded and was empty ----
const fills = ref<FillRow[]>([])
const hasMore = ref(false)
const fillsLoaded = ref(false)
const fillsError = ref('')
const loadingMore = ref(false)
let generation = 0

async function loadFills(reset: boolean) {
  const current = ++generation
  fillsError.value = ''
  if (reset) {
    fills.value = []
    hasMore.value = false
    fillsLoaded.value = false
    loadingMore.value = false
  } else {
    loadingMore.value = true
  }
  try {
    const page = await listEquipmentFills(equipment.value, reset ? 0 : fills.value.length)
    if (current !== generation) return
    fills.value = reset ? page.rows : [...fills.value, ...page.rows]
    hasMore.value = page.has_more
    fillsLoaded.value = true
  } catch (e) {
    if (current === generation) fillsError.value = (e as Error).message
  } finally {
    if (current === generation) loadingMore.value = false
  }
}
watch(equipment, () => loadFills(true), { immediate: true })

// ---- record a fill (managers) ----
// the latest date and the limit come from the server (`today`, `max_litres`)
const sheet = ref(false)
const litres = ref('')
const date = ref('')
const requestId = ref('')
const saving = ref(false)
const formError = ref('')
const saved = ref('')
const notices = ref<string[]>([])

function openSheet() {
  litres.value = ''
  date.value = figures.value?.today ?? ''
  requestId.value = newRequestId()
  formError.value = ''
  sheet.value = true
}

async function save() {
  if (!figures.value || saving.value) return
  const problem = validateFill(
    litres.value,
    date.value,
    figures.value.today,
    figures.value.max_litres,
  )
  if (problem) {
    formError.value =
      problem === 'litres'
        ? __('Enter the litres.', [], 'Card Mobile')
        : problem === 'max'
          ? __('A fill cannot be more than {0} litres.', [figures.value.max_litres], 'Card Mobile')
          : __('The date cannot be in the future.', [], 'Card Mobile')
    return
  }
  saving.value = true
  formError.value = ''
  try {
    const result = await registerDieselFill(
      equipment.value,
      Number(litres.value),
      date.value,
      requestId.value,
    )
    sheet.value = false
    saved.value =
      result.status === 'existing'
        ? __('This fill was already saved.', [], 'Card Mobile')
        : __('Fill saved as a draft. It waits for approval.', [], 'Card Mobile')
    notices.value = result.warnings
    loadFills(true)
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
        <p class="text-sm text-ink-gray-5" data-testid="basis">
          {{ formatLitres(figures.measured_litres) }} {{ __('L', [], 'Card Mobile') }} ·
          {{ formatLitres(figures.hours) }} {{ __('h', [], 'Card Mobile') }} ({{
            figures.hours_basis === 'engine_hours'
              ? __('engine hours', [], 'Card Mobile')
              : __('card hours', [], 'Card Mobile')
          }})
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
    <div
      v-if="saved"
      class="space-y-1 rounded-control bg-card-section p-3 text-sm"
      data-testid="saved"
    >
      <p>{{ saved }}</p>
      <p v-for="notice in notices" :key="notice" class="text-status-warn-fg" data-testid="notice">
        {{ notice }}
      </p>
    </div>

    <section class="space-y-2">
      <h2 class="text-sm font-medium text-ink-gray-5">{{ __('Fill log', [], 'Card Mobile') }}</h2>
      <ErrorMessage :message="fillsError" />
      <SkeletonRows v-if="!fillsLoaded && !fillsError" :rows="2" />
      <p
        v-else-if="fillsLoaded && !fills.length"
        class="rounded-card bg-card-section p-4 text-ink-gray-6"
        data-testid="no-fills"
      >
        {{ __('No fills recorded.', [], 'Card Mobile') }}
      </p>
      <ul
        v-else-if="fills.length"
        class="divide-y divide-card-line card-surface"
        data-testid="fills"
      >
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
        @click="loadFills(false)"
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
        :placeholder="__('Select date', [], 'Card Mobile')"
        :max="figures?.today"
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
