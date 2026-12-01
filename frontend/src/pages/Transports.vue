<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Badge, Button, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import { getDocForm, listDocs, type DocForm, type ListRow } from '../data/docs'
import { stateOf } from '../data/transport'
import { __ } from '../i18n'

// The transports the user may read, as Desk's list shows them. The price (amount) is a permlevel 0 field of this
// DocType, so it is in the rows for every reader, as on Desk; a column the roles cannot read is not drawn.
const router = useRouter()
const form = ref<DocForm | null>(null)
const rows = ref<ListRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const loading = ref(false)
const txt = ref('')
const state = ref('')
let ask = 0

const stateOptions = [
  { label: __('All', [], 'Card Mobile'), value: '' },
  { label: __('Draft', [], 'Card Mobile'), value: '0' },
  { label: __('Submitted', [], 'Card Mobile'), value: '1' },
  { label: __('Cancelled', [], 'Card Mobile'), value: '2' },
]
const has = (field: string) => !!rows.value?.some((r) => field in r)
const tone = (d: unknown) => (d === 1 ? 'green' : d === 2 ? 'gray' : 'amber')
const stateLabel = (d: unknown) => __(stateOf(Number(d)), [], 'Card Mobile')

async function load(more = false) {
  const id = ++ask
  loading.value = true
  error.value = ''
  try {
    const result = await listDocs(
      'Equipment Transport',
      { docstatus: state.value },
      txt.value,
      more ? rows.value?.length : 0,
      20,
    )
    if (id !== ask) return
    rows.value = more ? [...(rows.value ?? []), ...result.rows] : result.rows
    hasMore.value = result.has_more
  } catch (e) {
    if (id !== ask) return
    error.value = errorText(e)
    kind.value = errorKind(e)
  } finally {
    if (id === ask) loading.value = false
  }
}

onMounted(async () => {
  try {
    form.value = await getDocForm('Equipment Transport')
    await load()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
})
const open = (name: string) => router.push({ name: 'TransportView', params: { name } })
</script>

<template>
  <TopBar :title="__('Transports', [], 'Card Mobile')" back>
    <Button
      v-if="form?.create"
      variant="solid"
      theme="blue"
      icon-left="lucide-plus"
      :label="__('New transport', [], 'Card Mobile')"
      :route="{ name: 'TransportNew' }"
      data-testid="new-transport"
    />
  </TopBar>
  <div class="space-y-4 p-4">
    <form class="grid grid-cols-2 gap-2 lg:grid-cols-[1fr_12rem]" @submit.prevent="load()">
      <FormControl
        v-model="txt"
        type="search"
        size="md"
        class="col-span-2 lg:col-span-1"
        :label="__('Search', [], 'Card Mobile')"
        :placeholder="__('Transport, project or transporter', [], 'Card Mobile')"
      />
      <FormControl
        v-model="state"
        type="select"
        size="md"
        class="col-span-2 lg:col-span-1"
        :options="stateOptions"
        :label="__('Status', [], 'Card Mobile')"
        :placeholder="__('Select', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <button type="submit" class="sr-only">{{ __('Search', [], 'Card Mobile') }}</button>
    </form>

    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!rows" />
    <StateView
      v-else-if="!rows.length"
      kind="empty"
      :title="__('No transports found.', [], 'Card Mobile')"
    />
    <template v-else>
      <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="transport-rows">
        <li v-for="(row, i) in rows" :key="row.name" class="rise" :style="{ '--i': i }">
          <button
            type="button"
            class="press flex min-h-14 w-full items-center justify-between gap-2 p-3 text-start"
            @click="open(row.name)"
          >
            <span class="min-w-0">
              <span class="block truncate font-medium" dir="auto">{{ row.name }}</span>
              <span class="block truncate text-sm text-ink-gray-5" dir="auto">
                {{ [row.date, row.project, row.transport_supplier].filter(Boolean).join(' · ') }}
              </span>
            </span>
            <Badge :theme="tone(row.docstatus)" size="md" :label="stateLabel(row.docstatus)" />
          </button>
        </li>
      </ul>
      <div class="hidden overflow-x-auto card-surface lg:block">
        <table class="w-full text-start text-body-md" data-testid="transport-table">
          <thead class="bg-card-section text-label-md text-ink-gray-6">
            <tr>
              <th class="p-3 text-start">{{ __('Transport', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Date', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Project', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Transporter', [], 'Card Mobile') }}</th>
              <th v-if="has('amount')" class="p-3 text-end">
                {{ __('Amount', [], 'Card Mobile') }}
              </th>
              <th class="p-3 text-start">{{ __('Status', [], 'Card Mobile') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-card-line">
            <tr
              v-for="row in rows"
              :key="row.name"
              class="cursor-pointer hover:bg-card-section"
              tabindex="0"
              @click="open(row.name)"
              @keydown.enter="open(row.name)"
            >
              <td class="p-3 font-medium" dir="auto">{{ row.name }}</td>
              <td class="p-3">{{ row.date }}</td>
              <td class="p-3" dir="auto">{{ row.project }}</td>
              <td class="p-3" dir="auto">{{ row.transport_supplier }}</td>
              <td v-if="has('amount')" class="p-3 text-end tabular-nums">{{ row.amount }}</td>
              <td class="p-3">
                <Badge :theme="tone(row.docstatus)" size="md" :label="stateLabel(row.docstatus)" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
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
