<script setup lang="ts">
import { ref } from 'vue'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import TopBar from '../components/TopBar.vue'
import { listProjects, type ProjectRow } from '../data/management'

const rows = ref<ProjectRow[] | null>(null)
const error = ref('')
const kind = ref<StateKind>('error')
listProjects()
  .then((r) => (rows.value = r))
  .catch((e: unknown) => {
    error.value = errorText(e)
    kind.value = errorKind(e)
  })
const reload = () => window.location.reload()
</script>

<template>
  <TopBar :title="__('Projects', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <StateView v-if="error" :kind="kind" :message="error" retry @retry="reload" />
    <SkeletonRows v-if="!rows && !error" />
    <StateView
      v-else-if="rows && !rows.length"
      kind="empty"
      :title="__('No projects found.', [], 'Card Mobile')"
    />
    <div v-else-if="rows" class="space-y-3" data-testid="projects">
      <div
        v-for="(row, i) in rows"
        :key="row.project ?? ''"
        class="rise space-y-2 card-surface p-3"
        :style="{ '--i': i }"
      >
        <p class="truncate font-medium">
          {{ row.project || __('No project', [], 'Card Mobile') }}
        </p>
        <p class="text-sm text-ink-gray-5">
          {{ __('Equipment', [], 'Card Mobile') }} {{ row.equipment }} ·
          {{ __('Cards', [], 'Card Mobile') }} {{ row.cards }} ·
          {{ __('Hours', [], 'Card Mobile') }} {{ row.hours }}
        </p>
      </div>
    </div>
  </div>
</template>
