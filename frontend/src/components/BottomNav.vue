<script setup lang="ts">
import { computed, ref } from 'vue'
import { getSessionContext } from '../data/session'
import { __ } from '../i18n'

const profile = {
  to: { name: 'Profile' },
  icon: 'lucide-circle-user',
  label: __('Profile', [], 'Card Mobile'),
}
const operatorItems = [
  { to: { name: 'Home' }, icon: 'lucide-house', label: __('Home', [], 'Card Mobile') },
  { to: { name: 'NewRequest' }, icon: 'lucide-circle-plus', label: __('New request') },
  { to: { name: 'Requests' }, icon: 'lucide-list-checks', label: __('My requests') },
  { to: { name: 'DailyLogs' }, icon: 'lucide-clipboard-clock', label: __('Daily logs') },
  profile,
]
const cardsItem = {
  to: { name: 'MonthlyCards' },
  icon: 'lucide-calendar-days',
  label: __('Monthly cards', [], 'Card Mobile'),
}
// a catalog viewer (Card User) has no requests
const equipmentItem = {
  to: { name: 'Equipment' },
  icon: 'lucide-wrench',
  label: __('Equipment', [], 'Card Mobile'),
}
const transportsItem = {
  to: { name: 'Transports' },
  icon: 'lucide-truck',
  label: __('Transports', [], 'Card Mobile'),
}
const catalogItem = {
  to: { name: 'Catalog' },
  icon: 'lucide-book-open',
  label: __('Catalog', [], 'Card Mobile'),
}
// shown once the session is known, so a catalog viewer never sees the operator tabs
const catalogOnly = ref<boolean | null>(null)
const monthlyCards = ref(false)
const equipment = ref(false)
const transports = ref(false)
const portalRole = ref(true)
getSessionContext()
  .then((ctx) => {
    monthlyCards.value = !!ctx?.monthly_cards
    equipment.value = !!ctx?.equipment
    transports.value = !!ctx?.transports
    portalRole.value = !!ctx?.roles.length
    catalogOnly.value = !!ctx?.catalog_only
  })
  .catch(() => (catalogOnly.value = false))
const items = computed(() => {
  if (catalogOnly.value === null) return []
  // phase (a): whoever reads Monthly Cards in Desk gets the cards tab; without a portal role no request tabs
  if (catalogOnly.value || !portalRole.value)
    return [
      ...(catalogOnly.value ? [catalogItem] : []),
      ...(monthlyCards.value ? [cardsItem] : []),
      ...(equipment.value ? [equipmentItem] : []),
      ...(transports.value ? [transportsItem] : []),
      profile,
    ]
  return operatorItems
})
</script>

<template>
  <nav
    class="bottom-nav fixed bottom-0 left-1/2 z-10 w-full max-w-[480px] -translate-x-1/2 border-t border-card-line bg-card-surface"
  >
    <ul
      class="grid"
      :class="
        items.length === 5
          ? 'grid-cols-5'
          : items.length === 4
            ? 'grid-cols-4'
            : items.length === 3
              ? 'grid-cols-3'
              : 'grid-cols-2'
      "
    >
      <li v-for="item in items" :key="item.icon">
        <RouterLink
          :to="item.to"
          class="press relative flex min-h-[3.5rem] flex-col items-center justify-center gap-1 text-label-md text-card-muted"
          exact-active-class="nav-active !text-card-accent-strong font-medium"
        >
          <span
            class="nav-mark absolute inset-x-4 top-0 h-0.5 rounded-full bg-card-accent"
            aria-hidden="true"
          />
          <span :class="item.icon" class="size-5" aria-hidden="true" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </li>
    </ul>
  </nav>
</template>
