<script setup lang="ts">
import { TooltipProvider } from 'reka-ui'
import { RouterView } from 'vue-router'

import ToastHost from '@/design-system/ToastHost.vue'
import SettingsModal from '@/features/settings/SettingsModal.vue'
import { useAnnouncerStore } from '@/stores/announcer'
import { usePreferencesStore } from '@/stores/preferences'

usePreferencesStore()
const announcer = useAnnouncerStore()
</script>

<template>
  <TooltipProvider>
    <RouterView v-slot="{ Component, route }">
      <Transition name="screen" mode="out-in">
        <component :is="Component" :key="route.name" />
      </Transition>
    </RouterView>
    <ToastHost />
    <SettingsModal />
    <div class="sr-only" aria-live="polite">{{ announcer.polite }}</div>
    <div class="sr-only" aria-live="assertive">{{ announcer.assertive }}</div>
  </TooltipProvider>
</template>

<style>
.screen-enter-active,
.screen-leave-active {
  transition:
    opacity var(--dur-slow) var(--ease-in-out),
    transform var(--dur-slow) var(--ease-in-out);
}
.screen-enter-from {
  opacity: 0;
  transform: scale(0.98);
}
.screen-leave-to {
  opacity: 0;
}
</style>
