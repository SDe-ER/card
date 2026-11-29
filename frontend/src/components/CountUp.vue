<script setup lang="ts">
import { toRef } from 'vue'
import { useCountUp } from '../composables/useCountUp'

// A number that counts up when it appears or changes. Whole numbers only (no money, no units).
const props = defineProps<{ value: number }>()
const shown = useCountUp(toRef(props, 'value'))
</script>

<template>
  <span class="tabular-nums">{{ shown }}</span>
</template>
