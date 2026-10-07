<script setup lang="ts">
import { ref } from 'vue'

import type { SettingsPatch, SettingsView } from '@/api/types'
import ModeGuideModal from '@/features/modes/ModeGuideModal.vue'
import { useMatchStore } from '@/stores/match'

const props = defineProps<{ settings: SettingsView; editable: boolean }>()
const match = useMatchStore()
const guide = ref<'rules' | 'abilities' | null>(null)

const TURN_OPTIONS: { value: number | null; label: string }[] = [
  { value: 60, label: '60 s' },
  { value: 90, label: '90 s' },
  { value: 120, label: '120 s' },
  { value: null, label: 'Sem limite' },
]
const REFUTE_OPTIONS = [15, 30, 60]
const MODES: { value: 'classico' | 'habilidades'; label: string }[] = [
  { value: 'classico', label: 'Clássico' },
  { value: 'habilidades', label: 'Sexto Sentido' },
]

const TOGGLES: { key: keyof SettingsView; label: string; hint: string }[] = [
  {
    key: 'auto_refute_single',
    label: 'Refutação automática',
    hint: 'Mostra sozinho quando há só uma carta possível.',
  },
  {
    key: 'public_failed_accusation',
    label: 'Acusação errada pública',
    hint: 'Todos veem a combinação acusada.',
  },
  {
    key: 'last_standing_wins',
    label: 'Último restante vence',
    hint: 'Se sobrar um único jogador, ele vence.',
  },
  {
    key: 'bot_on_disconnect',
    label: 'Bot assume quem cair',
    hint: 'Após 2 min desconectado, um bot joga até a pessoa voltar.',
  },
  {
    key: 'broadcast',
    label: 'Modo transmissão',
    hint: 'Espectadores veem as habilidades e os eventos de todos. Mãos e envelope só no fim da partida.',
  },
]

function update(patch: SettingsPatch) {
  if (!props.editable) return
  void match.send({ type: 'UpdateSettings', settings: patch })
}
</script>

<template>
  <section class="settings panel" aria-labelledby="room-settings-title">
    <h2 id="room-settings-title" class="label muted">Configurações da sala</h2>
    <p v-if="!editable" class="body-sm subtle">Somente o anfitrião pode alterar.</p>

    <fieldset :disabled="!editable">
      <legend class="body-sm">Modo de jogo</legend>
      <div class="chips">
        <button
          v-for="opt in MODES"
          :key="opt.value"
          class="chip"
          :aria-pressed="(settings.mode ?? 'classico') === opt.value"
          @click="update({ mode: opt.value })"
        >
          {{ opt.label }}
        </button>
      </div>
      <p v-if="settings.mode === 'habilidades'" class="body-sm subtle hint">
        Cada detetive escolhe uma habilidade entre três e a usa pagando Intuição, que cresce a cada
        turno.
      </p>
    </fieldset>
    <!-- Outside the fieldset: anyone may read the guide, not only the host. -->
    <div v-if="settings.mode === 'habilidades'" class="guide-links">
      <button type="button" class="link" @click="guide = 'rules'">Como jogar</button>
      <button type="button" class="link" @click="guide = 'abilities'">Ver as habilidades</button>
    </div>
    <ModeGuideModal
      :open="guide !== null"
      :tab="guide ?? 'rules'"
      @update:open="(v: boolean) => !v && (guide = null)"
    />

    <fieldset :disabled="!editable">
      <legend class="body-sm">Tempo de turno</legend>
      <div class="chips">
        <button
          v-for="opt in TURN_OPTIONS"
          :key="String(opt.value)"
          class="chip"
          :aria-pressed="settings.turn_timer === opt.value"
          @click="update({ turn_timer: opt.value })"
        >
          {{ opt.label }}
        </button>
      </div>
    </fieldset>

    <fieldset :disabled="!editable">
      <legend class="body-sm">Tempo para refutar</legend>
      <div class="chips">
        <button
          v-for="value in REFUTE_OPTIONS"
          :key="value"
          class="chip"
          :aria-pressed="settings.refute_timer === value"
          @click="update({ refute_timer: value })"
        >
          {{ value }} s
        </button>
      </div>
    </fieldset>

    <label v-for="toggle in TOGGLES" :key="toggle.key" class="toggle">
      <input
        type="checkbox"
        :checked="!!settings[toggle.key]"
        :disabled="!editable"
        @change="update({ [toggle.key]: ($event.target as HTMLInputElement).checked })"
      />
      <span>
        <span class="toggle__label">{{ toggle.label }}</span>
        <span class="body-sm subtle">{{ toggle.hint }}</span>
      </span>
    </label>
  </section>
</template>

<style scoped>
.settings {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-4);
}
fieldset {
  border: 0;
  margin: 0;
  padding: 0;
}
legend {
  margin-bottom: var(--space-2);
  color: var(--text-muted);
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.chip {
  min-height: 36px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: transparent;
  cursor: pointer;
  font-size: 14px;
}
.chip[aria-pressed='true'] {
  border-color: var(--accent);
  color: var(--accent);
  box-shadow: inset 0 0 0 1px var(--accent);
}
fieldset:disabled .chip {
  cursor: default;
  opacity: 0.7;
}
.guide-links {
  display: flex;
  gap: var(--space-3);
  margin-top: calc(var(--space-2) * -1);
}
.link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--accent);
  font-size: 13px;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}
.toggle {
  display: flex;
  gap: var(--space-3);
  align-items: flex-start;
  cursor: pointer;
}
.toggle input {
  width: 20px;
  height: 20px;
  margin-top: 2px;
  accent-color: var(--accent);
}
.toggle > span {
  display: flex;
  flex-direction: column;
}
.toggle__label {
  font-weight: 600;
  font-size: 14px;
}
</style>
