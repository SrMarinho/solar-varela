<script setup lang="ts">
withDefaults(defineProps<{ size?: 'xs' | 'sm' | 'md' | 'lg' }>(), { size: 'md' })
</script>

<template>
  <div class="back chamfer" :class="`back--${size}`" role="img" aria-label="Verso de carta">
    <img src="/assets/ui/cards/back-dark.svg" alt="" draggable="false" />
  </div>
</template>

<style scoped>
.back {
  --w: 132px;
  width: var(--w);
  aspect-ratio: 5 / 7;
  border-radius: var(--radius-md);
  overflow: hidden;
  border: 1px solid var(--border-strong);
  background: var(--surface-2);
  box-shadow: var(--shadow-1);
}
.back--xs {
  --w: 64px;
}
.back--sm {
  --w: 96px;
}
.back--lg {
  --w: 220px;
}
.back img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>
