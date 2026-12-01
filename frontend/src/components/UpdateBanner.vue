<script setup lang="ts">
import { Button } from 'frappe-ui'
import { applyUpdate, updateReady } from '../update'
</script>

<template>
  <div
    v-if="updateReady"
    role="status"
    class="sticky top-0 z-20 flex items-center gap-3 border-b border-status-info-line bg-status-info-bg px-4 py-2 text-status-info-fg"
  >
    <p class="flex-1 text-body-sm">{{ __('A new version of Card is available.') }}</p>
    <Button size="sm" variant="solid" :label="__('Update', [], 'Card Mobile')" @click="applyUpdate" />
  </div>
</template>
