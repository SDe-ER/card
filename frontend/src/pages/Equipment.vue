<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Badge, Button, FormControl } from 'frappe-ui'
import SkeletonRows from '../components/SkeletonRows.vue'
import StateView from '../components/StateView.vue'
import TopBar from '../components/TopBar.vue'
import { errorText } from '../data/dailyLog'
import { errorKind, type StateKind } from '../data/states'
import { fieldOf, getDocForm, listDocs, type DocForm, type ListRow } from '../data/docs'
import { __ } from '../i18n'

// The equipment the user may read, as Desk's list shows it, with the same filters the user's roles allow. A column
// the user's roles cannot read (ownership, company) is not in the rows, so it is not drawn.
const router = useRouter()
const form = ref<DocForm | null>(null)
const rows = ref<ListRow[] | null>(null)
const hasMore = ref(false)
const error = ref('')
const kind = ref<StateKind>('error')
const loading = ref(false)
const txt = ref('')
const status = ref('')
const ownership = ref('')
let ask = 0

const options = (fieldname: string) => {
  const f = form.value ? fieldOf(form.value, fieldname) : undefined
  return ((f?.options as string[]) ?? []).map((o) => ({
    label: o ? __(o) : __('All', [], 'Card Mobile'),
    value: o,
  }))
}
const statusOptions = computed(() => options('status'))
const ownershipOptions = computed(() =>
  form.value?.filters.includes('ownership') ? options('ownership') : [],
)
const has = (field: string) => !!rows.value?.some((r) => field in r)

async function load(more = false) {
  const id = ++ask
  loading.value = true
  error.value = ''
  try {
    const result = await listDocs(
      'Card Equipment',
      { status: status.value, ownership: ownership.value },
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
    form.value = await getDocForm('Card Equipment')
    await load()
  } catch (e) {
    error.value = errorText(e)
    kind.value = errorKind(e)
  }
})
const open = (name: string) => router.push({ name: 'EquipmentView', params: { name } })
// the status colour: active green, stopped amber, in maintenance blue, ended gray
const tone = (s: unknown) =>
  s === 'نشطة' ? 'green' : s === 'متوقفة' ? 'amber' : s === 'في الصيانة' ? 'blue' : 'gray'
</script>

<template>
  <TopBar :title="__('Equipment', [], 'Card Mobile')" back>
    <Button
      v-if="form?.create"
      variant="solid"
      theme="blue"
      icon-left="lucide-plus"
      :label="__('New equipment', [], 'Card Mobile')"
      :route="{ name: 'EquipmentNew' }"
      data-testid="new-equipment"
    />
  </TopBar>
  <div class="space-y-4 p-4">
    <form class="grid grid-cols-2 gap-2 lg:grid-cols-[1fr_12rem_12rem]" @submit.prevent="load()">
      <FormControl
        v-model="txt"
        type="search"
        size="md"
        class="col-span-2 lg:col-span-1"
        :label="__('Search', [], 'Card Mobile')"
        :placeholder="__('Name, plate or serial number', [], 'Card Mobile')"
      />
      <FormControl
        v-if="statusOptions.length"
        v-model="status"
        type="select"
        :placeholder="__('Select', [], 'Card Mobile')"
        size="md"
        :options="statusOptions"
        :label="__('Status', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <FormControl
        v-if="ownershipOptions.length"
        v-model="ownership"
        type="select"
        :placeholder="__('Select', [], 'Card Mobile')"
        size="md"
        :options="ownershipOptions"
        :label="__('Ownership', [], 'Card Mobile')"
        @update:model-value="load()"
      />
      <button type="submit" class="sr-only">{{ __('Search', [], 'Card Mobile') }}</button>
    </form>

    <StateView v-if="error" :kind="kind" :message="error" retry @retry="load()" />
    <SkeletonRows v-else-if="!rows" />
    <StateView
      v-else-if="!rows.length"
      kind="empty"
      :title="__('No equipment found.', [], 'Card Mobile')"
    />
    <template v-else>
      <ul class="divide-y divide-card-line card-surface lg:hidden" data-testid="equipment-rows">
        <li v-for="(row, i) in rows" :key="row.name" class="rise" :style="{ '--i': i }">
          <button
            type="button"
            class="press flex min-h-14 w-full items-center justify-between gap-2 p-3 text-start"
            @click="open(row.name)"
          >
            <span class="min-w-0">
              <span class="block truncate font-medium" dir="auto">{{
                row.equipment_name || row.name
              }}</span>
              <span class="block truncate text-sm text-ink-gray-5" dir="auto">
                {{ [row.name, row.current_project, row.plate_no].filter(Boolean).join(' · ') }}
              </span>
            </span>
            <Badge
              v-if="row.status"
              :theme="tone(row.status)"
              size="md"
              :label="__(String(row.status))"
            />
          </button>
        </li>
      </ul>
      <div class="hidden overflow-x-auto card-surface lg:block">
        <table class="w-full text-start text-body-md" data-testid="equipment-table">
          <thead class="bg-card-section text-label-md text-ink-gray-6">
            <tr>
              <th class="p-3 text-start">{{ __('Equipment', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Type', [], 'Card Mobile') }}</th>
              <th v-if="has('company')" class="p-3 text-start">
                {{ __('Company', [], 'Card Mobile') }}
              </th>
              <th v-if="has('ownership')" class="p-3 text-start">
                {{ __('Ownership', [], 'Card Mobile') }}
              </th>
              <th class="p-3 text-start">{{ __('Project', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Operator', [], 'Card Mobile') }}</th>
              <th class="p-3 text-start">{{ __('Plate number', [], 'Card Mobile') }}</th>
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
              <td class="p-3" dir="auto">
                <span class="font-medium">{{ row.equipment_name || row.name }}</span>
                <span class="block text-label-md text-ink-gray-5">{{ row.name }}</span>
              </td>
              <td class="p-3" dir="auto">{{ row.equipment_type }}</td>
              <td v-if="has('company')" class="p-3" dir="auto">{{ row.company }}</td>
              <td v-if="has('ownership')" class="p-3">
                {{ row.ownership ? __(String(row.ownership)) : '' }}
              </td>
              <td class="p-3" dir="auto">{{ row.current_project }}</td>
              <td class="p-3" dir="auto">{{ row.operator_name }}</td>
              <td class="p-3" dir="auto">{{ row.plate_no }}</td>
              <td class="p-3">
                <Badge
                  v-if="row.status"
                  :theme="tone(row.status)"
                  size="md"
                  :label="__(String(row.status))"
                />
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
