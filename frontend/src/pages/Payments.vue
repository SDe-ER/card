<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { formatAmount } from '../data/monthlyCards'
import {
  getPaymentAccess,
  listPayments,
  rowEquipment,
  type PaymentKind,
  type PaymentRow,
} from '../data/payments'
import { errorKind, type StateKind } from '../data/states'
import { __ } from '../i18n'

// Supplier payments, customer collections and cash payments tied to Card records, read only. The server lists what
// the user reads in Desk and the Card amount rule allows; there is no button that posts, approves or edits.
const kinds = ref<PaymentKind[]>([])
const kind = ref<PaymentKind>('supplier')
const rows = ref<PaymentRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const moreError = ref('')
const state = ref<StateKind>('error')
const loading = ref(false)
const txt = ref('')
const fromDate = ref('')
const toDate = ref('')
let ask = 0

const tabs = computed(() =>
  kinds.value.map((k) => ({
    kind: k,
    label:
      k === 'supplier'
        ? __('Supplier payments', [], 'Card Mobile')
        : k === 'customer'
          ? __('Customer collections', [], 'Card Mobile')
          : __('Cash payments', [], 'Card Mobile'),
  })),
)

async function load(more = false) {
  const id = ++ask
  loading.value = true
  error.value = ''
  moreError.value = ''
  try {
    const result = await listPayments({
      kind: kind.value,
      txt: txt.value,
      from_date: fromDate.value,
      to_date: toDate.value,
      start: more ? rows.value?.length : 0,
      page_length: 20,
    })
    if (id !== ask) return
    rows.value = more ? [...(rows.value ?? []), ...result.rows] : result.rows
    hasMore.value = result.has_more
  } catch (e) {
    if (id !== ask) return
    // a failed "Show more" keeps the rows already loaded and says so next to the button
    if (more && rows.value) moreError.value = errorText(e)
    else {
      error.value = errorText(e)
      state.value = errorKind(e)
    }
  } finally {
    if (id === ask) loading.value = false
  }
}

function choose(next: PaymentKind) {
  if (next === kind.value) return
  kind.value = next
  rows.value = null
  load()
}

onMounted(async () => {
  try {
    kinds.value = (await getPaymentAccess()).kinds
    kind.value = kinds.value[0]
    await load()
  } catch (e) {
    error.value = errorText(e)
    state.value = errorKind(e)
  }
})

const cardsLabel = (row: PaymentRow) =>
  row.cards.map((c) => c.name).join(', ') + (row.cards_total > row.cards.length ? ' …' : '')
const partyLabel = (row: PaymentRow) => row.party_name || row.party || ''
const moneyLabel = (row: PaymentRow) => `${formatAmount(row.amount)} ${row.currency ?? ''}`.trim()
</script>

<template>
  <TopBar :title="__('Payments', [], 'Card Mobile')" back />
  <div class="space-y-4 p-4">
    <p
      class="rounded-card bg-card-section p-3 text-sm text-ink-gray-6"
      data-testid="view-only-notice"
    >
      {{ __('View only; posting and approval are done on Desk.', [], 'Card Mobile') }}
    </p>

    <div v-if="tabs.length > 1" class="grid grid-cols-3 gap-2" role="tablist">
      <Button
        v-for="tab in tabs"
        :key="tab.kind"
        role="tab"
        :variant="tab.kind === kind ? 'solid' : 'subtle'"
        :label="tab.label"
        :data-testid="`tab-${tab.kind}`"
        @click="choose(tab.kind)"
      />
    </div>

    <form class="grid grid-cols-2 gap-2 lg:grid-cols-[1fr_10rem_10rem]" @submit.prevent="load()">
      <FormControl
        v-model="txt"
        class="col-span-2 lg:col-span-1"
        type="search"
        size="md"
        :label="__('Search', [], 'Card Mobile')"
        :placeholder="__('Reference, party, card or machine', [], 'Card Mobile')"
      />
      <FormControl
        v-model="fromDate"
        type="date"
        size="md"
        :label="__('From date', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <FormControl
        v-model="toDate"
        type="date"
        size="md"
        :label="__('To date', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <button type="submit" class="sr-only">{{ __('Search', [], 'Card Mobile') }}</button>
    </form>

    <StateView v-if="error" :kind="state" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!rows" />
    <StateView
      v-else-if="!rows.length"
      kind="empty"
      :title="__('No payments linked to Card records for this filter.', [], 'Card Mobile')"
    />
    <template v-else>
      <!-- phone: one row per payment -->
      <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="payments">
        <li v-for="(row, i) in rows" :key="row.name" class="rise p-3" :style="{ '--i': i }">
          <div class="flex items-start justify-between gap-2">
            <span class="min-w-0">
              <span class="block truncate font-medium" dir="auto">{{ partyLabel(row) }}</span>
              <span class="block truncate text-sm text-ink-gray-5">
                {{ [row.name, row.posting_date].filter(Boolean).join(' · ') }}
              </span>
            </span>
            <span class="shrink-0 font-medium tabular-nums">{{ moneyLabel(row) }}</span>
          </div>
          <p v-if="rowEquipment(row).length" class="mt-1 truncate text-sm" dir="auto">
            {{ rowEquipment(row).join(', ') }}
          </p>
          <p v-if="row.cards.length" class="truncate text-sm text-ink-gray-5">
            {{ cardsLabel(row) }}
          </p>
        </li>
      </ul>
      <!-- wide screen: a table -->
      <div class="hidden overflow-x-auto card-surface lg:block">
        <table class="w-full text-start text-body-md" data-testid="payments-table">
          <thead class="bg-card-section text-label-md text-ink-gray-6">
            <tr>
              <th class="p-3 text-start">{{ __('Reference', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Date', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Party', [], 'Card Mobile') }}</th>
              <th class="p-3 text-end">{{ __('Amount', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Equipment', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Cards', [], 'Card Mobile') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-card-line">
            <tr v-for="row in rows" :key="row.name">
              <td class="p-3 font-medium">{{ row.name }}</td>
              <td class="p-3 tabular-nums">{{ row.posting_date }}</td>
              <td class="p-3" dir="auto">{{ partyLabel(row) }}</td>
              <td class="p-3 text-end tabular-nums">{{ moneyLabel(row) }}</td>
              <td class="p-3" dir="auto">{{ rowEquipment(row).join(', ') }}</td>
              <td class="p-3">{{ cardsLabel(row) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="moreError" class="text-sm text-status-bad-fg" role="alert" data-testid="more-error">
        {{ moreError }}
      </p>
      <Button
        v-if="hasMore"
        variant="subtle"
        class="h-11 w-full"
        :loading="loading"
        :label="__('Show more', [], 'Card Mobile')"
        @click="load(true)"
      />
    </template>
  </div>
</template>
