<script setup lang="ts">
import { useRouter } from 'vue-router'

import BaseButton from '@/design-system/BaseButton.vue'
import DecoDivider from '@/design-system/DecoDivider.vue'
import { usePreferencesStore } from '@/stores/preferences'

const router = useRouter()
const preferences = usePreferencesStore()

function back() {
  if (window.history.length > 1) router.back()
  else void router.push({ name: 'menu' })
}
</script>

<template>
  <main class="settings">
    <BaseButton variant="ghost" icon="back" @click="back">Voltar</BaseButton>
    <h1 class="display-lg">Configurações</h1>
    <DecoDivider />

    <section class="group panel">
      <h2 class="label muted">Aparência</h2>
      <div class="row" role="radiogroup" aria-label="Tema">
        <span>Tema</span>
        <div class="chips">
          <button
            v-for="t in ['dark', 'light', 'system'] as const"
            :key="t"
            class="chip"
            role="radio"
            :aria-checked="preferences.theme === t"
            @click="preferences.theme = t"
          >
            {{ t === 'dark' ? 'Escuro' : t === 'light' ? 'Claro' : 'Sistema' }}
          </button>
        </div>
      </div>
      <div class="row" role="radiogroup" aria-label="Reduzir movimento">
        <span>Reduzir movimento</span>
        <div class="chips">
          <button
            v-for="m in ['system', 'on', 'off'] as const"
            :key="m"
            class="chip"
            role="radio"
            :aria-checked="preferences.reduceMotionChoice === m"
            @click="preferences.reduceMotionChoice = m"
          >
            {{ m === 'system' ? 'Sistema' : m === 'on' ? 'Ligado' : 'Desligado' }}
          </button>
        </div>
      </div>
    </section>

    <section class="group panel">
      <h2 class="label muted">Jogo</h2>
      <div class="row" role="radiogroup" aria-label="Confirmação de acusação">
        <span>Confirmar acusação</span>
        <div class="chips">
          <button
            class="chip"
            role="radio"
            :aria-checked="preferences.confirmMode === 'hold'"
            @click="preferences.confirmMode = 'hold'"
          >
            Segurar botão
          </button>
          <button
            class="chip"
            role="radio"
            :aria-checked="preferences.confirmMode === 'type'"
            @click="preferences.confirmMode = 'type'"
          >
            Digitar “ACUSAR”
          </button>
        </div>
      </div>
      <label class="row">
        <span>Auto-marcação do bloco do detetive</span>
        <input v-model="preferences.notebookAutoMark" type="checkbox" />
      </label>
      <p class="body-sm subtle">
        Idioma: Português (Brasil). Som e música chegam numa próxima versão.
      </p>
    </section>
  </main>
</template>

<style scoped>
.settings {
  max-width: 720px;
  margin: 0 auto;
  padding: var(--space-5) var(--space-4) var(--space-7);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  align-items: stretch;
}
.settings > :first-child {
  align-self: flex-start;
}
.group {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-5);
}
.row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-3);
}
.row input[type='checkbox'] {
  width: 22px;
  height: 22px;
  accent-color: var(--accent);
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.chip {
  min-height: 40px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: transparent;
  cursor: pointer;
}
.chip[aria-checked='true'] {
  border-color: var(--accent);
  color: var(--accent);
  box-shadow: inset 0 0 0 1px var(--accent);
}
</style>
