<script setup lang="ts">
import { computed } from 'vue'

import { useCatalogStore } from '@/stores/catalog'

const props = defineProps<{
  abilityId: string
  /** Turns until it is ready again (0 = ready). */
  readyIn?: number
  usesLeft?: number | null
  selected?: boolean
  compact?: boolean
}>()

const catalog = useCatalogStore()
const ability = computed(() => catalog.ability(props.abilityId))

const CATEGORY: Record<string, string> = {
  investigacao: 'Investigação',
  movimento: 'Movimento',
  palpite: 'Palpite',
  defesa: 'Defesa',
  intuicao: 'Intuição',
}
</script>

<template>
  <article
    class="ability"
    :class="[
      `ability--${ability.category}`,
      { 'is-selected': selected, 'is-compact': compact, 'is-cooling': (readyIn ?? 0) > 0 },
    ]"
  >
    <header class="ability__head">
      <span class="ability__cost" :aria-label="`Custa ${ability.cost} de Intuição`">
        {{ ability.cost }}
      </span>
      <div class="ability__title">
        <h3>{{ ability.name }}</h3>
        <span class="ability__category">{{ CATEGORY[ability.category] ?? '' }}</span>
      </div>
    </header>
    <p class="ability__text">{{ ability.description }}</p>
    <footer class="ability__meta">
      <span v-if="(readyIn ?? 0) > 0">Recarrega em {{ readyIn }}</span>
      <span v-else-if="ability.uses"> {{ usesLeft ?? ability.uses }}× por partida </span>
      <span v-else
        >Recarga {{ ability.cooldown }} {{ ability.cooldown === 1 ? 'turno' : 'turnos' }}</span
      >
    </footer>
  </article>
</template>

<style scoped>
.ability {
  --tone: var(--accent);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--border-strong);
  border-top: 3px solid var(--tone);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  text-align: left;
  transition:
    border-color var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out),
    opacity var(--dur-base) var(--ease-out);
}
.ability--investigacao {
  --tone: var(--info);
}
.ability--movimento {
  --tone: var(--success, #4fb286);
}
.ability--palpite {
  --tone: var(--accent);
}
.ability--defesa {
  --tone: var(--danger);
}
.ability--intuicao {
  --tone: #9a6bc4;
}
.ability.is-selected {
  border-color: var(--tone);
  box-shadow:
    0 0 0 1px var(--tone),
    0 0 18px color-mix(in srgb, var(--tone) 35%, transparent);
}
.ability.is-cooling {
  opacity: 0.6;
}
.ability__head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
.ability__cost {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--tone) 22%, var(--surface-3));
  border: 1px solid var(--tone);
  color: var(--text);
  font-weight: 700;
  font-size: 14px;
}
.ability__title {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.ability__title h3 {
  margin: 0;
  overflow: hidden;
  font-family: var(--font-display);
  font-size: 16px;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.ability__category {
  color: var(--tone);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.ability__text {
  margin: 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 18px;
}
.ability__meta {
  color: var(--text-subtle);
  font-size: 11px;
}
.is-compact {
  padding: var(--space-2);
  gap: 4px;
}
.is-compact .ability__text {
  font-size: 12px;
  line-height: 16px;
}
</style>
