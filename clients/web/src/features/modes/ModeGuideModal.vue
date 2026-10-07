<script setup lang="ts">
import AppModal from '@/design-system/AppModal.vue'

import SixthSenseGuide from './SixthSenseGuide.vue'

/** The "Sexto Sentido" guide over the lobby: rules and the ability cards. */
const open = defineModel<boolean>('open', { required: true })
defineProps<{ tab?: 'rules' | 'abilities' }>()
</script>

<template>
  <AppModal
    v-model:open="open"
    title="Sexto Sentido"
    description="O modo com habilidades pagas com Intuição."
    tone="dark"
    width="1040px"
  >
    <SixthSenseGuide :tab="tab ?? 'rules'" />
  </AppModal>
</template>
