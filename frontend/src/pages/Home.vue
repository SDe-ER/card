<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button, ErrorMessage } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import { List, ListCell, ListRow, ListRows } from 'frappe-ui/list'
import TopBar from '../components/TopBar.vue'
import StatusBadge from '../components/StatusBadge.vue'
import HomeKpis from '../components/HomeKpis.vue'
import ManagementLinks from '../components/ManagementLinks.vue'
import { getHomeContext, type HomeContext } from '../data/home'
import { getPortal, type PortalContext } from '../data/needs'
import { canOpen as canOpenStatements } from '../data/statements'
import { canOpen as canOpenReports } from '../data/reports'
import { getSessionContext, type SessionContext } from '../data/session'

const ctx = ref<SessionContext | null>(null)
const portal = ref<PortalContext | null>(null)
const error = ref('')
const home = ref<HomeContext | null>(null)

getSessionContext()
  .then((c) => (ctx.value = c))
  .catch(() => null) // the router already sent a failed lookup to the retry screen
// the server sends KPIs by role; a failure leaves the operator sections as they are
getHomeContext()
  .then((h) => (home.value = h))
  .catch(() => null)
getPortal(true)
  .then((p) => (portal.value = p))
  .catch((e: Error) => (error.value = e.message))

const pending = computed(
  () =>
    portal.value?.requests.filter((r) => !['Approved', 'Rejected'].includes(r.review_status)) ??
    [],
)
// Supervisors and managers review and approve in CARD Desk (Card Mobile screens come later).
const reviewer = computed(() => ctx.value?.roles.some((r) => r !== 'Card Operator') ?? false)
</script>

<template>
  <TopBar title="Card" />
  <div class="space-y-5 p-4">
    <p class="text-lg font-medium" data-testid="employee">{{ ctx?.employee?.employee_name }}</p>

    <ManagementLinks v-if="home?.reviewer" :cards="!!ctx?.monthly_cards" />

    <RouterLink
      v-if="canOpenStatements(ctx?.statements)"
      :to="{ name: 'Statements' }"
      class="press rise flex min-h-11 items-center gap-3 card-surface p-3"
      data-testid="statements-link"
    >
      <span class="lucide-file-text size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
      <span class="grow">{{ __('Statements', [], 'Card Mobile') }}</span>
      <span
        class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
        aria-hidden="true"
      />
    </RouterLink>

    <RouterLink
      v-if="canOpenReports(ctx?.reports)"
      :to="{ name: 'Reports' }"
      class="press rise flex min-h-11 items-center gap-3 card-surface p-3"
      data-testid="reports-link"
    >
      <span class="lucide-list-checks size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
      <span class="grow">{{ __('Reports', [], 'Card Mobile') }}</span>
      <span
        class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
        aria-hidden="true"
      />
    </RouterLink>

    <HomeKpis v-if="home" :home="home" />

    <SkeletonRows v-if="!portal && !error" />
    <ErrorMessage :message="error" />

    <template v-if="portal">
      <Button
        v-if="portal.machines.length"
        class="h-12 w-full"
        size="lg"
        variant="solid"
        theme="blue"
        icon-left="lucide-circle-plus"
        :label="__('New request')"
        :route="{ name: 'NewRequest' }"
      />

      <section class="space-y-2">
        <h2 class="text-sm font-medium text-ink-gray-5">
          {{ __('Equipment', [], 'Card Mobile') }}
        </h2>
        <p v-if="!portal.machines.length" class="rounded-card bg-card-section p-4 text-ink-gray-6">
          {{ __('No equipment is assigned to you this month.') }}
        </p>
        <List
          v-else
          :columns="['auto', 'minmax(0,1fr)']"
          divider="inset"
          class="list-gap-3 list-row-px-4 card-surface"
          data-testid="machines"
        >
          <ListRows :items="portal.machines" v-slot="{ item: m }">
            <ListRow class="min-h-17 py-3">
              <ListCell>
                <span class="lucide-truck size-5 text-ink-gray-5" aria-hidden="true" />
              </ListCell>
              <ListCell>
                <RouterLink
                  :to="{ name: 'EquipmentDiesel', params: { name: m.name } }"
                  class="block min-w-0"
                  data-testid="diesel-link"
                >
                  <p class="truncate font-medium">{{ m.equipment_name || m.name }}</p>
                  <p v-if="m.project" class="truncate text-sm text-ink-gray-5">{{ m.project }}</p>
                </RouterLink>
              </ListCell>
            </ListRow>
          </ListRows>
        </List>
      </section>

      <RouterLink
        :to="{ name: 'Requests' }"
        class="press rise flex min-h-[3.5rem] items-center justify-between card-surface p-4"
        style="--i: 1"
      >
        <span>{{ __('My requests') }}</span>
        <span class="flex items-center gap-2">
          <StatusBadge v-if="pending.length" status="Pending" />
          <span class="text-ink-gray-5">{{ portal.requests.length }}</span>
          <span
            class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
            aria-hidden="true"
          />
        </span>
      </RouterLink>

      <RouterLink
        :to="{ name: 'DailyLogs' }"
        class="press rise flex min-h-[3.5rem] items-center justify-between card-surface p-4"
        style="--i: 2"
        data-testid="daily-logs-link"
      >
        <span>{{ __('My daily logs') }}</span>
        <span
          class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
          aria-hidden="true"
        />
      </RouterLink>

      <RouterLink
        :to="{ name: 'MyCards' }"
        class="press rise flex min-h-[3.5rem] items-center justify-between card-surface p-4"
        style="--i: 3"
        data-testid="my-cards-link"
      >
        <span>{{ __('My monthly cards', [], 'Card Mobile') }}</span>
        <span
          class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
          aria-hidden="true"
        />
      </RouterLink>

      <RouterLink
        v-if="home && !home.reviewer"
        :to="{ name: 'MaintenanceMachines' }"
        class="press rise flex min-h-[3.5rem] items-center justify-between card-surface p-4"
        style="--i: 4"
        data-testid="maintenance-link"
      >
        <span>{{ __('Maintenance', [], 'Card Mobile') }}</span>
        <span
          class="lucide-chevron-right size-4 text-ink-gray-5 rtl:rotate-180"
          aria-hidden="true"
        />
      </RouterLink>

      <a
        v-if="reviewer"
        href="/app/equipment-needs-review"
        class="press rise flex min-h-[3.5rem] items-center justify-between card-surface p-4"
        style="--i: 4"
      >
        <span>{{ __('Equipment Needs Review') }}</span>
        <span class="lucide-external-link size-4 text-ink-gray-5" aria-hidden="true" />
      </a>
    </template>
  </div>
</template>
