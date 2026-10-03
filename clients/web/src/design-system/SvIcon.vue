<script setup lang="ts">
export type IconName =
  | 'menu'
  | 'close'
  | 'back'
  | 'logout'
  | 'panel-expand'
  | 'panel-collapse'
  | 'notebook'
  | 'log'
  | 'settings'
  | 'sound-on'
  | 'sound-muted'
  | 'music'
  | 'volume'
  | 'theme-light'
  | 'theme-dark'
  | 'help'
  | 'pause'
  | 'dice'
  | 'move'
  | 'suggest'
  | 'accuse'
  | 'show-card'
  | 'pass-turn'
  | 'secret-passage'
  | 'discarded'
  | 'confirmed'
  | 'suspected'
  | 'edit-note'
  | 'success'
  | 'warning'
  | 'error'
  | 'info'
  | 'lock'
  | 'timer'
  | 'eye'
  | 'eye-hidden'
  | 'connection-lost'
  | 'copy'
  | 'invite'
  | 'share'
  | 'host'
  | 'ready'
  | 'not-ready'
  | 'remove-player'
  | 'add-bot'
  | 'zoom-in'
  | 'zoom-out'
  | 'recenter'
  | 'filter'
  | 'spinner'

withDefaults(defineProps<{ name: IconName; size?: number; label?: string }>(), { size: 24 })
</script>

<template>
  <svg
    class="sv-icon"
    :class="{ spin: name === 'spinner' }"
    :width="size"
    :height="size"
    :role="label ? 'img' : undefined"
    :aria-label="label"
    :aria-hidden="label ? undefined : 'true'"
    focusable="false"
  >
    <use :href="`/icons-sprite.svg#sv-${name}`" />
  </svg>
</template>

<style scoped>
.sv-icon {
  flex: none;
  color: currentColor;
}
.spin {
  animation: spin 900ms linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
