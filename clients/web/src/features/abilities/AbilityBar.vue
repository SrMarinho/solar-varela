<script setup lang="ts">
import { computed, ref } from 'vue'

import type { AbilityOption } from '@/api/types'
import BaseButton from '@/design-system/BaseButton.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

import AbilityCard from './AbilityCard.vue'
import AbilityDraftModal from './AbilityDraftModal.vue'
import AbilityTargetModal from './AbilityTargetModal.vue'

/**
 * "Habilidades" mode, kept compact: Intuição and one icon per ability. An icon opens
 * that ability's card (name, description, cost, cooldown) with the button to use it.
 */
const match = useMatchStore()
const catalog = useCatalogStore()

const draftOpen = ref(false)
const aiming = ref<string | null>(null)
const opened = ref<string | null>(null)

const mine = computed(() => match.players.find((p) => p.player_id === match.myId))
const points = computed(() => mine.value?.intuition ?? 0)
const cap = computed(() => mine.value?.intuition_cap ?? 6)
const abilities = computed(() => match.affordances?.abilities ?? [])
const offer = computed(() => match.affordances?.ability_offer ?? null)
const armed = computed(() => new Set((match.me?.armed ?? []).map((e) => e.ability_id)))
const detail = computed(() => abilities.value.find((a) => a.ability_id === opened.value) ?? null)

function initials(id: string): string {
  return catalog
    .ability(id)
    .name.split(/\s+/)
    .filter((w) => w.length > 2)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join('')
}

function toggle(id: string) {
  opened.value = opened.value === id ? null : id
}

function use(option: AbilityOption) {
  if (!option.usable || match.sending) return
  opened.value = null
  if (catalog.ability(option.ability_id).target === 'none') {
    void match.send({ type: 'UseAbility', ability_id: option.ability_id, target: {} })
  } else {
    aiming.value = option.ability_id
  }
}
</script>

<template>
  <section class="abilities" aria-label="Habilidades">
    <div class="abilities__row">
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
              'is-open': opened === option.ability_id,
              'is-armed': armed.has(option.ability_id),
            },
          ]"
          :aria-expanded="opened === option.ability_id"
          :aria-label="catalog.ability(option.ability_id).name"
          :title="catalog.ability(option.ability_id).name"
          @click="toggle(option.ability_id)"
        >
          {{ initials(option.ability_id) }}
          <span class="icon__cost" aria-hidden="true">{{ option.cost }}</span>
        </button>
      </div>
    </div>

    <div v-if="detail" class="detail">
      <AbilityCard
        :ability-id="detail.ability_id"
        :ready-in="detail.ready_in"
        :uses-left="detail.uses_left"
        compact
      />
      <p v-if="armed.has(detail.ability_id)" class="detail__note">Efeito ativo.</p>
      <div class="detail__actions">
        <span v-if="!detail.usable && detail.reason && !detail.ready_in" class="detail__reason">{{
          detail.reason
        }}</span>
        <BaseButton
          size="sm"
          variant="primary"
          :disabled="!detail.usable"
          :loading="match.sending"
          @click="use(detail)"
        >
          Usar · {{ detail.cost }}
        </BaseButton>
      </div>
    </div>

    <AbilityDraftModal v-model:open="draftOpen" />
    <AbilityTargetModal :ability-id="aiming" @close="aiming = null" />
  </section>
</template>

<style scoped>
.abilities {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
}
.abilities__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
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
  gap: 6px;
}
.icon {
  --tone: var(--accent);
  position: relative;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 1px solid color-mix(in srgb, var(--tone) 50%, var(--border-strong));
  border-radius: 50%;
  background: var(--surface-3);
  color: var(--text-muted);
  font-family: var(--font-display);
  font-size: 13px;
  font-weight: 700;
  opacity: 0.55;
  cursor: pointer;
  transition:
    opacity var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out);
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
.icon.is-ready {
  opacity: 1;
  border-color: var(--tone);
  color: var(--text);
  box-shadow: 0 0 8px color-mix(in srgb, var(--tone) 40%, transparent);
}
.icon.is-open {
  opacity: 1;
  outline: 2px solid var(--tone);
  outline-offset: 1px;
}
.icon.is-armed::after {
  content: '';
  position: absolute;
  inset: -4px;
  border: 1px dashed var(--tone);
  border-radius: 50%;
}
.icon__cost {
  position: absolute;
  right: -5px;
  bottom: -5px;
  display: grid;
  place-items: center;
  min-width: 16px;
  height: 16px;
  padding: 0 3px;
  border-radius: var(--radius-full);
  background: #9a6bc4;
  color: #fff;
  font-family: var(--font-body, inherit);
  font-size: 10px;
}
.icon--offer {
  opacity: 1;
  border-color: var(--accent);
  color: var(--accent);
  animation: call 2s ease-in-out infinite;
}
@keyframes call {
  50% {
    box-shadow: 0 0 14px color-mix(in srgb, var(--accent) 55%, transparent);
  }
}
.detail {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.detail__note {
  margin: 0;
  color: var(--accent);
  font-size: 12px;
}
.detail__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}
.detail__reason {
  flex: 1;
  color: var(--text-subtle);
  font-size: 12px;
  line-height: 16px;
}
@media (prefers-reduced-motion: reduce) {
  .icon--offer {
    animation: none;
  }
}
</style>
