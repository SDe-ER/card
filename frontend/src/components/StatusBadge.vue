<script setup lang="ts">
import { computed } from 'vue'
import { Badge } from 'frappe-ui'
import { themeOf } from '../data/statusTone'

const props = defineProps<{ status: string }>()

const theme = computed(() => themeOf(props.status || 'Pending'))
</script>

<template>
  <Badge :theme="theme" size="md" :label="__(status || 'Pending', [], 'Card Mobile')" />
</template>
