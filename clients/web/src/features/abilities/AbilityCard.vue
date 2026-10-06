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

// Every catalog ability owns an illustration named after its stable server id.
const art = computed(() => `/assets/abilities/${props.abilityId}.webp`)
const dossier = computed(() => !props.compact)

const CATEGORY: Record<string, string> = {
  investigacao: 'Investigação',
  movimento: 'Movimento',
  palpite: 'Palpite',
  defesa: 'Defesa',
  intuicao: 'Intuição',
}

const TARGET: Record<string, string> = {
  none: 'Sem alvo',
  player: 'Jogador',
  player_card: 'Jogador + carta',
  card: 'Carta',
  suspect: 'Suspeito',
  weapon: 'Arma',
  room: 'Cômodo',
  value: 'Valor',
  trio: 'Trio',
  ability: 'Habilidade',
}

const targetLabel = computed(() => TARGET[ability.value.target] ?? 'Especial')
const availability = computed(() => {
  const wait = props.readyIn ?? 0
  if (wait > 0) return `Em ${wait} ${wait === 1 ? 'turno' : 'turnos'}`
  if (ability.value.uses) {
    const left = props.usesLeft ?? ability.value.uses
    if (ability.value.uses === 1 && props.usesLeft == null) return 'Uso único'
    return `${left} ${left === 1 ? 'uso' : 'usos'}`
  }
  return `${ability.value.cooldown} ${ability.value.cooldown === 1 ? 'turno' : 'turnos'}`
})
</script>

<template>
  <article
    class="ability"
    :class="[
      `ability--${ability.category}`,
      {
        'has-art': dossier,
        'is-selected': selected,
        'is-compact': compact,
        'is-cooling': (readyIn ?? 0) > 0,
      },
    ]"
  >
    <div v-if="dossier" class="ability__art" aria-hidden="true">
      <img :src="art" alt="" loading="lazy" draggable="false" />
      <span class="ability__cost ability__cost--dossier">
        <strong>{{ ability.cost }}</strong>
        <small>INT</small>
      </span>
      <span v-if="selected" class="ability__selection">✓</span>
    </div>
    <div class="ability__body">
      <header class="ability__head">
        <span
          v-if="!dossier"
          class="ability__cost"
          :aria-label="`Custa ${ability.cost} de Intuição`"
        >
          {{ ability.cost }}
        </span>
        <div class="ability__title">
          <h3>{{ ability.name }}</h3>
          <span class="ability__category">
            <span v-if="dossier" class="ability__seal" aria-hidden="true" />
            {{ CATEGORY[ability.category] ?? '' }}
          </span>
        </div>
      </header>
      <p class="ability__text">{{ ability.description }}</p>
      <footer v-if="dossier" class="ability__dossier-meta">
        <span>
          <small>Alvo</small>
          <strong>{{ targetLabel }}</strong>
        </span>
        <span>
          <small>{{ (readyIn ?? 0) > 0 ? 'Disponível' : ability.uses ? 'Usos' : 'Recarga' }}</small>
          <strong>{{ availability }}</strong>
        </span>
      </footer>
      <footer v-else class="ability__meta">
        <span v-if="(readyIn ?? 0) > 0">Recarrega em {{ readyIn }}</span>
        <span v-else-if="ability.uses"> {{ usesLeft ?? ability.uses }}× por partida </span>
        <span v-else
          >Recarga {{ ability.cooldown }} {{ ability.cooldown === 1 ? 'turno' : 'turnos' }}</span
        >
      </footer>
    </div>
  </article>
</template>

<style scoped>
.ability {
  --tone: var(--accent);
  position: relative;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border-strong);
  border-top: 3px solid var(--tone);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  overflow: hidden;
  text-align: left;
  transition:
    border-color var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out),
    opacity var(--dur-base) var(--ease-out);
}
.ability.has-art {
  aspect-ratio: 5 / 7;
  border-top-width: 1px;
  border-color: color-mix(in srgb, var(--tone) 58%, var(--border-strong));
  box-shadow: var(--shadow-2);
  isolation: isolate;
  transition:
    transform var(--dur-base) var(--ease-out),
    border-color var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out),
    opacity var(--dur-base) var(--ease-out);
}
.ability.has-art::before {
  position: absolute;
  z-index: 4;
  inset: 5px;
  border: 1px solid color-mix(in srgb, var(--tone) 34%, transparent);
  border-radius: calc(var(--radius-md) - 3px);
  content: '';
  pointer-events: none;
}
.ability.has-art:hover {
  transform: translateY(-4px);
  border-color: var(--tone);
  box-shadow: var(--shadow-3);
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
  border-color: var(--accent);
  box-shadow:
    0 0 0 1px var(--accent),
    0 0 24px color-mix(in srgb, var(--accent) 32%, transparent);
  transform: translateY(-6px);
}
.ability.is-cooling {
  opacity: 0.6;
}
.ability__art {
  position: relative;
  flex: 0 0 auto;
  width: 100%;
  aspect-ratio: 4 / 3;
  overflow: hidden;
  border-bottom: 1px solid color-mix(in srgb, var(--tone) 70%, var(--border));
  background: var(--bg);
}
.ability__art::after {
  position: absolute;
  inset: 45% 0 0;
  background: linear-gradient(
    to bottom,
    transparent,
    color-mix(in srgb, var(--surface-2) 52%, transparent)
  );
  content: '';
  pointer-events: none;
}
.ability__art img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.ability__body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
  padding: var(--space-3);
}
.has-art .ability__body {
  position: relative;
  gap: 5px;
  padding: 11px 13px 10px;
  background:
    linear-gradient(color-mix(in srgb, var(--tone) 4%, transparent), transparent 45%),
    var(--surface-2);
}
.has-art .ability__body::after {
  position: absolute;
  z-index: -1;
  right: -26px;
  bottom: -33px;
  width: 150px;
  height: 75px;
  background: url('/assets/ui/deco/fan.svg') center / contain no-repeat;
  content: '';
  opacity: 0.045;
  pointer-events: none;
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
.ability__cost--dossier {
  position: absolute;
  z-index: 3;
  top: 10px;
  left: 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border: 1px solid var(--accent-hover);
  border-radius: 9px;
  corner-shape: bevel;
  background: color-mix(in srgb, #18121f 90%, transparent);
  box-shadow:
    inset 0 0 0 3px color-mix(in srgb, var(--accent) 15%, transparent),
    0 6px 18px rgb(0 0 0 / 0.45);
  color: var(--text);
  line-height: 1;
  text-align: center;
}
.ability__cost--dossier strong {
  font: 700 18px/19px var(--font-display);
}
.ability__cost--dossier small {
  color: #b991ce;
  font: 700 7px/9px var(--font-ui);
  letter-spacing: 0.12em;
}
.ability__selection {
  position: absolute;
  z-index: 3;
  top: 12px;
  right: 12px;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 1px solid var(--accent-hover);
  background: var(--accent);
  color: var(--on-accent);
  font-size: 14px;
  font-weight: 800;
  clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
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
.has-art .ability__title h3 {
  font-size: 18px;
  line-height: 22px;
}
.ability__category {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--tone);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.has-art .ability__category {
  order: -1;
  font-size: 9px;
  letter-spacing: 0.14em;
}
.ability__seal {
  width: 7px;
  height: 7px;
  border: 1px solid currentColor;
  transform: rotate(45deg);
}
.ability__text {
  margin: 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 18px;
}
.ability__meta {
  margin-top: auto;
  color: var(--text-subtle);
  font-size: 11px;
}
.ability__dossier-meta {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  margin-top: auto;
  padding-top: 6px;
  border-top: 1px solid color-mix(in srgb, var(--tone) 28%, var(--border));
}
.ability__dossier-meta > span {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.ability__dossier-meta > span + span {
  padding-left: 9px;
  border-left: 1px solid color-mix(in srgb, var(--tone) 22%, var(--border));
}
.ability__dossier-meta small {
  color: var(--text-subtle);
  font-size: 8px;
  font-weight: 600;
  line-height: 10px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}
.ability__dossier-meta strong {
  overflow: hidden;
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 600;
  line-height: 14px;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.is-compact {
  aspect-ratio: auto;
}
.is-compact .ability__body {
  gap: 4px;
  padding: var(--space-2);
}
.is-compact .ability__text {
  font-size: 12px;
  line-height: 16px;
}
</style>
