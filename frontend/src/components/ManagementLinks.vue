<script setup lang="ts">
import { computed } from 'vue'
// Entry points of the management view (issue #358), drawn for reviewers only.
const links = [
  { to: { name: 'ManagementFleet' }, icon: 'lucide-truck', label: 'Fleet' },
  { to: { name: 'ManagementProjects' }, icon: 'lucide-folder-kanban', label: 'Projects' },
  { to: { name: 'ManagementCards' }, icon: 'lucide-calendar-days', label: 'Monthly cards' },
  { to: { name: 'MaintenanceMachines' }, icon: 'lucide-wrench', label: 'Maintenance' },
]
// a role that reads the cards in Desk gets the full editor (phase a); a Card Supervisor keeps the hours list
const props = defineProps<{ cards?: boolean; payments?: boolean }>()
const shown = computed(() => [
  ...links.map((l) =>
    props.cards && l.label === 'Monthly cards' ? { ...l, to: { name: 'MonthlyCards' } } : l,
  ),
  // issue #364: read-only payments lists, only for a user the server admits
  ...(props.payments
    ? [{ to: { name: 'Payments' }, icon: 'lucide-banknote', label: 'Payments' }]
    : []),
])
</script>

<template>
  <nav class="space-y-2" data-testid="management-links">
    <RouterLink
      v-for="(link, i) in shown"
      :key="link.label"
      :to="link.to"
      class="press rise flex min-h-11 items-center gap-3 card-surface p-3"
      :style="{ '--i': i }"
    >
      <span :class="link.icon" class="size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
      <span class="grow">{{ __(link.label, [], 'Card Mobile') }}</span>
      <span
        class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
        aria-hidden="true"
      />
    </RouterLink>
  </nav>
</template>
