<script setup lang="ts">
import { computed, ref } from 'vue'

import type { AbilityOption } from '@/api/types'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

import AbilityDraftModal from './AbilityDraftModal.vue'
import AbilityTargetModal from './AbilityTargetModal.vue'

/**
 * "Habilidades" mode: Intuição and one icon per ability. Clicking an icon uses it
 * (or opens the target picker); hovering any icon lists every held ability beside
 * the panel with its description, cost and state.
 */
const match = useMatchStore()
const catalog = useCatalogStore()

const draftOpen = ref(false)
const aiming = ref<string | null>(null)
const hovered = ref<string | null>(null)
const root = ref<HTMLElement | null>(null)
const tipStyle = ref<Record<string, string>>({})

const mine = computed(() => match.players.find((p) => p.player_id === match.myId))
const points = computed(() => mine.value?.intuition ?? 0)
const cap = computed(() => mine.value?.intuition_cap ?? 6)
const abilities = computed(() => match.affordances?.abilities ?? [])
const offer = computed(() => match.affordances?.ability_offer ?? null)
const armed = computed(() => new Set((match.me?.armed ?? []).map((e) => e.ability_id)))

const CATEGORY: Record<string, string> = {
  investigacao: 'Investigação',
  movimento: 'Movimento',
  palpite: 'Palpite',
  defesa: 'Defesa',
  intuicao: 'Intuição',
}
const TIP_WIDTH = 320
const GAP = 10

function initials(id: string): string {
  return catalog
    .ability(id)
    .name.split(/\s+/)
    .filter((w) => w.length > 2)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join('')
}

function status(option: AbilityOption): string {
  if (armed.value.has(option.ability_id)) return 'Efeito ativo'
  if (option.ready_in > 0) return `Recarrega em ${option.ready_in}`
  if (option.usable) return 'Pronta · clique para usar'
  return option.reason ?? 'Indisponível'
}

function show(id: string) {
  hovered.value = id
  const rect = root.value?.getBoundingClientRect()
  if (!rect) return
  // Beside the panel (towards the board) when there is room, otherwise below it.
  if (rect.left >= TIP_WIDTH + GAP * 2) {
    tipStyle.value = {
      top: `${rect.top}px`,
      left: `${rect.left - TIP_WIDTH - GAP}px`,
      maxHeight: `calc(100vh - ${rect.top + 16}px)`,
    }
  } else {
    tipStyle.value = {
      top: `${rect.bottom + GAP}px`,
      left: `${Math.max(GAP, Math.min(rect.left, window.innerWidth - TIP_WIDTH - GAP))}px`,
      maxHeight: `calc(100vh - ${rect.bottom + GAP + 16}px)`,
    }
  }
}

function hide() {
  hovered.value = null
}

function use(option: AbilityOption) {
  if (!option.usable || match.sending) return
  hide()
  if (catalog.ability(option.ability_id).target === 'none') {
    void match.send({ type: 'UseAbility', ability_id: option.ability_id, target: {} })
  } else {
    aiming.value = option.ability_id
  }
}
</script>

<template>
  <section ref="root" class="abilities" aria-label="Habilidades">
    <div class="intuition" :aria-label="`Intuição: ${points} de ${cap}`">
      <span class="intuition__label">Intuição</span>
      <span class="intuition__pips" aria-hidden="true">
        <span v-for="n in cap" :key="n" class="pip" :class="{ 'is-on': n <= points }" />
      </span>
      <span class="intuition__value">{{ points }}</span>
    </div>

    <div class="icons">
      <button
        v-if="offer"
        class="icon icon--offer"
        aria-label="Escolher habilidade inicial"
        title="Escolher habilidade inicial"
        @click="draftOpen = true"
      >
        ?
      </button>
      <button
        v-for="option in abilities"
        :key="option.ability_id"
        class="icon"
        :class="[
          `icon--${catalog.ability(option.ability_id).category}`,
          {
            'is-ready': option.usable,
            'is-hovered': hovered === option.ability_id,
            'is-armed': armed.has(option.ability_id),
          },
        ]"
        :aria-disabled="!option.usable"
        :aria-label="`${catalog.ability(option.ability_id).name} · ${option.cost} de Intuição · ${status(option)}`"
        @mouseenter="show(option.ability_id)"
        @mouseleave="hide"
        @focus="show(option.ability_id)"
        @blur="hide"
        @click="use(option)"
      >
        {{ initials(option.ability_id) }}
        <span class="icon__cost" aria-hidden="true">{{ option.cost }}</span>
        <span v-if="option.ready_in > 0" class="icon__wait" aria-hidden="true">{{
          option.ready_in
        }}</span>
      </button>
    </div>

    <AbilityDraftModal v-model:open="draftOpen" />
    <AbilityTargetModal :ability-id="aiming" @close="aiming = null" />

    <Teleport to="body">
      <Transition name="tip">
        <div v-if="hovered" class="tip" :style="tipStyle" role="tooltip">
          <article
            v-for="option in abilities"
            :key="option.ability_id"
            class="tip__item"
            :class="[
              `tip__item--${catalog.ability(option.ability_id).category}`,
              { 'is-current': hovered === option.ability_id, 'is-ready': option.usable },
            ]"
          >
            <header class="tip__head">
              <span class="tip__cost">{{ option.cost }}</span>
              <div class="tip__title">
                <strong>{{ catalog.ability(option.ability_id).name }}</strong>
                <span class="tip__category">{{
                  CATEGORY[catalog.ability(option.ability_id).category] ?? ''
                }}</span>
              </div>
            </header>
            <p class="tip__text">{{ catalog.ability(option.ability_id).description }}</p>
            <footer class="tip__status">{{ status(option) }}</footer>
          </article>
        </div>
      </Transition>
    </Teleport>
  </section>
</template>

<style scoped>
.abilities {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
}
.intuition {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.intuition__label {
  color: var(--text-subtle);
  font-size: 11px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}
.intuition__pips {
  display: flex;
  gap: 3px;
}
.pip {
  width: 8px;
  height: 8px;
  border: 1px solid #9a6bc4;
  border-radius: 50%;
}
.pip.is-on {
  background: #9a6bc4;
  box-shadow: 0 0 6px color-mix(in srgb, #9a6bc4 70%, transparent);
}
.intuition__value {
  font-weight: 700;
  font-size: 13px;
}
.icons {
  display: flex;
  gap: 8px;
}
.icon {
  --tone: var(--accent);
  position: relative;
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: 1px solid color-mix(in srgb, var(--tone) 50%, var(--border-strong));
  border-radius: 50%;
  background: var(--surface-3);
  color: var(--text-muted);
  font-family: var(--font-display);
  font-size: 13px;
  font-weight: 700;
  opacity: 0.55;
  cursor: not-allowed;
  transition:
    opacity var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out),
    transform var(--dur-base) var(--ease-out);
}
.icon--investigacao {
  --tone: var(--info);
}
.icon--movimento {
  --tone: var(--success, #4fb286);
}
.icon--defesa {
  --tone: var(--danger);
}
.icon--intuicao {
  --tone: #9a6bc4;
}
.icon.is-hovered {
  opacity: 1;
}
.icon.is-ready {
  opacity: 1;
  border-color: var(--tone);
  color: var(--text);
  box-shadow: 0 0 8px color-mix(in srgb, var(--tone) 40%, transparent);
  cursor: pointer;
}
.icon.is-ready:hover {
  transform: translateY(-1px);
  background: color-mix(in srgb, var(--tone) 18%, var(--surface-3));
  box-shadow: 0 0 14px color-mix(in srgb, var(--tone) 60%, transparent);
}
.icon:focus-visible {
  outline: 2px solid var(--tone);
  outline-offset: 2px;
}
.icon.is-armed::after {
  content: '';
  position: absolute;
  inset: -4px;
  border: 1px dashed var(--tone);
  border-radius: 50%;
}
.icon__cost,
.icon__wait {
  position: absolute;
  bottom: -5px;
  display: grid;
  place-items: center;
  min-width: 16px;
  height: 16px;
  padding: 0 3px;
  border-radius: var(--radius-full);
  color: #fff;
  font-family: var(--font-body, inherit);
  font-size: 10px;
}
.icon__cost {
  right: -5px;
  background: #9a6bc4;
}
.icon__wait {
  left: -5px;
  background: var(--surface-1, #222);
  border: 1px solid var(--border-strong);
  color: var(--text-muted);
}
.icon--offer {
  opacity: 1;
  border-color: var(--accent);
  color: var(--accent);
  cursor: pointer;
  animation: call 2s ease-in-out infinite;
}
@keyframes call {
  50% {
    box-shadow: 0 0 14px color-mix(in srgb, var(--accent) 55%, transparent);
  }
}

/* Teleported to body: the scoped styles still apply to its elements. */
.tip {
  position: fixed;
  z-index: 60;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  width: 320px;
  padding: var(--space-2);
  overflow-y: auto;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  box-shadow: var(--shadow-lg, 0 12px 32px rgb(0 0 0 / 35%));
  pointer-events: none;
}
.tip__item {
  --tone: var(--accent);
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: var(--space-2);
  border: 1px solid transparent;
  border-left: 3px solid var(--tone);
  border-radius: var(--radius-sm);
  opacity: 0.7;
}
.tip__item--investigacao {
  --tone: var(--info);
}
.tip__item--movimento {
  --tone: var(--success, #4fb286);
}
.tip__item--defesa {
  --tone: var(--danger);
}
.tip__item--intuicao {
  --tone: #9a6bc4;
}
.tip__item.is-current {
  opacity: 1;
  border-color: color-mix(in srgb, var(--tone) 60%, transparent);
  border-left-color: var(--tone);
  background: color-mix(in srgb, var(--tone) 10%, var(--surface-3));
}
.tip__head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
.tip__cost {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: 1px solid #9a6bc4;
  border-radius: 50%;
  background: color-mix(in srgb, #9a6bc4 22%, var(--surface-3));
  font-size: 12px;
  font-weight: 700;
}
.tip__title {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.tip__title strong {
  font-family: var(--font-display);
  font-size: 14px;
}
.tip__category {
  color: var(--tone);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.tip__text {
  margin: 0;
  color: var(--text-muted);
  font-size: 12px;
  line-height: 16px;
}
.tip__status {
  color: var(--text-subtle);
  font-size: 11px;
}
.tip__item.is-ready .tip__status {
  color: var(--tone);
}
.tip-enter-active,
.tip-leave-active {
  transition: opacity var(--dur-base) var(--ease-out);
}
.tip-enter-from,
.tip-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .icon--offer {
    animation: none;
  }
}
</style>
