<script setup lang="ts">
// Placeholder rows while data loads (opacity pulse; motion off with prefers-reduced-motion).
withDefaults(defineProps<{ rows?: number }>(), { rows: 3 })
</script>

<template>
  <div class="space-y-3" role="status" aria-busy="true">
    <div v-for="n in rows" :key="n" class="skeleton h-16 w-full" />
  </div>
</template>
