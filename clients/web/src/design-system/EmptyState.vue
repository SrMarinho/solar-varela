<script setup lang="ts">
defineProps<{ image: 'no-cards' | 'no-log' | 'no-notes' | 'no-players'; text: string }>()
</script>

<template>
  <div class="empty">
    <img :src="`/assets/ui/empty/${image}.svg`" alt="" width="120" height="120" />
    <p class="body-sm muted">{{ text }}</p>
  </div>
</template>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-5);
  text-align: center;
}
.empty img {
  opacity: 0.7;
}
</style>
