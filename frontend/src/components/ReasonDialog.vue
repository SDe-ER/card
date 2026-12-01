<script setup lang="ts">
import { ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import { __ } from '../i18n'

// A confirmation, with a reason when `reason` is set (cancel, reopen, return for correction). The server
// refuses an empty reason too; the button only waits until one is typed.
const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{
  title: string
  message?: string
  confirmLabel: string
  reason?: boolean
  danger?: boolean
  busy?: boolean
}>()
const emit = defineEmits<{ confirm: [reason: string] }>()

const text = ref('')
watch(open, (now) => {
  if (now) text.value = ''
})
const blocked = () => !!props.reason && !text.value.trim()
</script>

<template>
  <Dialog v-model:open="open" :title="title" :message="message" size="sm">
    <FormControl
      v-if="reason"
      v-model="text"
      type="textarea"
      :label="__('Reason', [], 'Card Mobile')"
      data-testid="reason"
    />
    <template #actions>
      <div class="flex w-full justify-end gap-2">
        <Button variant="subtle" :label="__('Close', [], 'Card Mobile')" @click="open = false" />
        <Button
          variant="solid"
          :theme="danger ? 'red' : 'blue'"
          :label="confirmLabel"
          :loading="busy"
          :disabled="blocked()"
          data-testid="confirm"
          @click="emit('confirm', text.trim())"
        />
      </div>
    </template>
  </Dialog>
</template>
