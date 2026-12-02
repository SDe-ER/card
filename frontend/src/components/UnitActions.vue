<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import LinkField from './LinkField.vue'
import { errorText } from '../data/dailyLog'
import { __ } from '../i18n'
import { moveComponent, replaceComponent, todayLocal, type RowValues } from '../data/docs'

// The two actions of the Desk form for a unit (a machine made of components): replace a component from a date, or
// move it to another unit. They call the same server methods as the Desk buttons, which check the write right of
// the components table, the project and the approved cards.
const props = defineProps<{ unit: string; components: RowValues[] }>()
const emit = defineEmits<{ done: [] }>()

const mode = ref<'' | 'replace' | 'move'>('')
const component = ref('')
const target = ref<string | null>(null)
const date = ref(todayLocal())
const reason = ref('')
const busy = ref(false)
const problem = ref('')

// the pieces that are in the unit now (no end date)
const live = computed(() => props.components.filter((r) => r.component && !r.to_date))
const options = computed(() =>
  live.value.map((r) => ({ label: String(r.component), value: String(r.component) })),
)

function open(next: 'replace' | 'move') {
  mode.value = next
  problem.value = ''
  target.value = null
  component.value = String(live.value[0]?.component ?? '')
}
async function run() {
  busy.value = true
  problem.value = ''
  try {
    if (mode.value === 'replace')
      await replaceComponent(
        props.unit,
        component.value,
        String(target.value),
        date.value,
        reason.value,
      )
    else
      await moveComponent(
        props.unit,
        component.value,
        String(target.value),
        date.value,
        reason.value,
      )
    mode.value = ''
    emit('done')
  } catch (e) {
    problem.value = errorText(e)
  } finally {
    busy.value = false
  }
}
const title = computed(() =>
  mode.value === 'replace'
    ? __('Replace a component', [], 'Card Mobile')
    : __('Move a component', [], 'Card Mobile'),
)
</script>

<template>
  <div v-if="live.length" class="flex flex-wrap gap-2" data-testid="unit-actions">
    <Button
      variant="subtle"
      :label="__('Replace a component', [], 'Card Mobile')"
      @click="open('replace')"
    />
    <Button
      variant="subtle"
      :label="__('Move a component', [], 'Card Mobile')"
      @click="open('move')"
    />
  </div>
  <Dialog
    :open="mode !== ''"
    :title="title"
    size="sm"
    @update:open="(v: boolean) => !v && (mode = '')"
  >
    <div class="space-y-3">
      <FormControl
        v-model="component"
        type="select"
        :placeholder="__('Select', [], 'Card Mobile')"
        size="md"
        :options="options"
        :label="__('Component', [], 'Card Mobile')"
      />
      <LinkField
        v-model="target"
        doctype="Card Equipment"
        fieldname="component"
        table="components"
        :label="
          mode === 'replace'
            ? __('New component', [], 'Card Mobile')
            : __('Target unit', [], 'Card Mobile')
        "
      />
      <FormControl
        v-model="date"
        type="date"
        :placeholder="__('Select date', [], 'Card Mobile')"
        size="md"
        :label="__('From date', [], 'Card Mobile')"
      />
      <FormControl v-model="reason" type="textarea" :label="__('Reason', [], 'Card Mobile')" />
      <p v-if="problem" class="text-sm text-status-bad-fg" role="alert">{{ problem }}</p>
    </div>
    <template #actions>
      <div class="flex w-full justify-end gap-2">
        <Button variant="subtle" :label="__('Close', [], 'Card Mobile')" @click="mode = ''" />
        <Button
          variant="solid"
          theme="blue"
          :loading="busy"
          :disabled="!component || !target"
          :label="__('Confirm', [], 'Card Mobile')"
          @click="run"
        />
      </div>
    </template>
  </Dialog>
</template>
