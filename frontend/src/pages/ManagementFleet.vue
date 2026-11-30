<script setup lang="ts">
import { ref, watch } from 'vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import TopBar from '../components/TopBar.vue'
import {
  getManagementContext,
  latestOnly,
  listAllEquipment,
  type FleetRow,
  type ManagementContext,
} from '../data/management'

const ctx = ref<ManagementContext | null>(null)
const rows = ref<FleetRow[] | null>(null)
const truncated = ref(false)
const ownership = ref('')
const error = ref('')
const kind = ref<StateKind>('error')

getManagementContext()
  .then((c) => (ctx.value = c))
  .catch((e: unknown) => {
    error.value = errorText(e)
    kind.value = errorKind(e)
  })

// only the newest filter answer is drawn, and a new load clears the previous error
const load = latestOnly(listAllEquipment, {
  start: () => {
    rows.value = null
    error.value = ''
  },
  ok: (r) => {
    rows.value = r.rows
    truncated.value = r.truncated
  },
  fail: (_message, e) => {
    error.value = errorText(e)
    kind.value = errorKind(e)
  },
})

watch(ownership, (value) => load({ ownership: value }), { immediate: true })
const reload = () => window.location.reload()
</script>

<template>
  <TopBar :title="__('Fleet', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="reload" />
    <div v-if="ctx?.ownership.length" class="flex flex-wrap gap-2" data-testid="ownership-filter">
      <button
        v-for="option in ['', ...ctx.ownership]"
        :key="option"
        type="button"
        class="min-h-11 rounded-full border border-card-line bg-card-surface px-4 text-body-md"
        :class="
          ownership === option
            ? '!border-card-accent-strong bg-status-info-bg font-medium text-status-info-fg'
            : ''
        "
        @click="ownership = option"
      >
        {{ option || __('All', [], 'Card Mobile') }}
      </button>
    </div>
    <SkeletonRows v-if="!rows && !error" />
    <StateView
      v-else-if="rows && !rows.length"
      kind="empty"
      :title="__('No equipment found.', [], 'Card Mobile')"
    />
    <ul
      v-else-if="rows"
      :key="ownership"
      class="fade-in divide-y divide-card-line card-surface"
      data-testid="fleet"
    >
      <li v-for="(row, i) in rows" :key="row.name" class="rise" :style="{ '--i': i }">
        <RouterLink
          :to="{ name: 'EquipmentDiesel', params: { name: row.name } }"
          class="press flex min-h-11 items-center gap-3 p-3"
          data-testid="diesel-link"
        >
          <div class="min-w-0 grow">
            <p class="truncate font-medium">{{ row.equipment_name || row.name }}</p>
            <p class="truncate text-sm text-ink-gray-5">
              {{
                [row.current_project, row.ownership, row.operator_name].filter(Boolean).join(' · ')
              }}
            </p>
          </div>
          <span class="lucide-fuel size-4 text-ink-gray-5" aria-hidden="true" />
        </RouterLink>
      </li>
    </ul>
    <p v-if="truncated" class="text-sm text-ink-gray-5" data-testid="truncated">
      {{ __('Only the first rows are shown.', [], 'Card Mobile') }}
    </p>
  </div>
</template>
