<template>
  <div class="divider" role="separator" aria-hidden="true">
    <span class="line" />
    <span class="diamond" />
    <span class="line" />
  </div>
</template>

<style scoped>
.divider {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  color: var(--accent);
  margin: var(--space-4) 0;
}
.line {
  flex: 1;
  height: 1px;
  background: currentColor;
  opacity: 0.6;
}
.diamond {
  width: 10px;
  height: 10px;
  border: 1px solid currentColor;
  transform: rotate(45deg);
}
</style>
