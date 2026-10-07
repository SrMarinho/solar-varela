<script setup lang="ts">
import { useSettingsDialog } from '@/composables/useSettingsDialog'
import AppModal from '@/design-system/AppModal.vue'
import { usePreferencesStore } from '@/stores/preferences'
import { useTutorialStore } from '@/stores/tutorial'

/** Preferences as an overlay over whatever screen is open; they apply as they change. */
const { open } = useSettingsDialog()
const preferences = usePreferencesStore()
const tutorial = useTutorialStore()
</script>

<template>
  <AppModal v-model:open="open" title="Configurações" width="560px">
    <div class="settings">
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
        <button
          v-if="tutorial.completedVersion"
          type="button"
          class="tutorial-reset"
          @click="tutorial.resetCompletion"
        >
          Reexibir tutorial no menu
        </button>
      </section>
    </div>
  </AppModal>
</template>

<style scoped>
.settings {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.group {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-4);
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
.tutorial-reset {
  align-self: flex-start;
  min-height: 36px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--accent);
  cursor: pointer;
  text-decoration: underline;
}
</style>
