<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useSettingsDialog } from '@/composables/useSettingsDialog'
import SvIcon from '@/design-system/SvIcon.vue'
import { usePreferencesStore } from '@/stores/preferences'
import { useAccountStore } from '@/stores/account'

defineProps<{ subtitle?: string; meta?: string }>()
defineEmits<{ leave: [] }>()

const router = useRouter()
const preferences = usePreferencesStore()
const account = useAccountStore()
const { show: showSettings } = useSettingsDialog()
const logo = computed(
  () =>
    `/assets/brand/logo-horizontal-${preferences.resolvedTheme === 'dark' ? 'dark' : 'light'}.svg`,
)
</script>

<template>
  <header class="header" :class="{ 'header--titled': $slots.title }">
    <div class="header__start">
      <button
        class="header__brand"
        aria-label="Ir para o menu"
        @click="router.push({ name: 'menu' })"
      >
        <img :src="logo" alt="O Caso do Solar Varela" height="32" />
      </button>
      <span v-if="subtitle" class="label header__sub">{{ subtitle }}</span>
      <span v-if="meta" class="label header__meta mono">{{ meta }}</span>
    </div>
    <div v-if="$slots.title" class="header__title"><slot name="title" /></div>
    <div class="header__actions">
      <slot />
      <button
        class="account-link"
        @click="router.push({ name: account.authenticated ? 'profile' : 'login' })"
      >
        {{ account.account?.username ?? 'Entrar' }}
      </button>
      <button class="icon-btn" aria-label="Configurações" @click="showSettings">
        <SvIcon name="settings" />
      </button>
      <button class="icon-btn header__leave" aria-label="Sair" @click="$emit('leave')">
        <SvIcon name="logout" />
        <span class="hide-sm">Sair</span>
      </button>
    </div>
  </header>
</template>

<style scoped>
.header {
  display: flex;
  align-items: center;
  gap: var(--space-5);
  min-height: 60px;
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--border);
  background: var(--bg);
}
.header__start {
  display: flex;
  align-items: center;
  gap: var(--space-5);
}
/* A centred title: equal side tracks keep it on the page's axis while there is room. */
.header--titled {
  display: grid;
  grid-template-columns: minmax(max-content, 1fr) auto minmax(max-content, 1fr);
}
.header__brand {
  display: flex;
  border: 0;
  padding: 0;
  background: none;
  cursor: pointer;
}
.header__brand img {
  height: 32px;
  width: auto;
}
.header__sub,
.header__meta {
  color: var(--text-subtle);
}
.header__title {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}
.header__actions {
  display: flex;
  align-items: center;
  gap: var(--space-1);
  margin-left: auto;
}
.icon-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-width: var(--touch);
  height: var(--touch);
  justify-content: center;
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.account-link {
  min-height: 36px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--text-muted);
  cursor: pointer;
}
.icon-btn:hover {
  background: var(--surface-3);
  color: var(--text);
}
@media (max-width: 900px) {
  .header__sub,
  .header__meta,
  .hide-sm {
    display: none;
  }
}
</style>
