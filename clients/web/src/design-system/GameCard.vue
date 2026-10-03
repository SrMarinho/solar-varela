<script setup lang="ts">
import { computed } from 'vue'

import { kindLabel, useCatalogStore } from '@/stores/catalog'

const props = withDefaults(
  defineProps<{
    cardId: string
    size?: 'xs' | 'sm' | 'md' | 'lg'
    selected?: boolean
    disabled?: boolean
    highlighted?: boolean
    interactive?: boolean
    /** Notebook hint shown in pickers (✗ / ✓ / ?) without blocking the choice. */
    hint?: 'nao_tem' | 'tem' | 'talvez' | null
    /** Prefer the ambient illustration when the card has one. */
    scene?: boolean
  }>(),
  { size: 'md' },
)
defineEmits<{ select: [string] }>()

const catalog = useCatalogStore()
const card = computed(() => catalog.card(props.cardId))
const art = computed(() => (props.scene && card.value.sceneImage) || card.value.image)
const sceneArt = computed(() => props.scene && !!card.value.sceneImage)
const sealIcon = computed(() => `/assets/ui/cards/seal-${card.value.kind}-dark.svg`)
const hintLabel = computed(() =>
  props.hint === 'nao_tem'
    ? 'descartado'
    : props.hint === 'tem'
      ? 'confirmado'
      : props.hint === 'talvez'
        ? 'suspeita'
        : '',
)
</script>

<template>
  <component
    :is="interactive ? 'button' : 'div'"
    :type="interactive ? 'button' : undefined"
    class="card"
    :class="[
      `card--${size}`,
      `card--${card.kind}`,
      {
        'is-selected': selected,
        'is-disabled': disabled,
        'is-highlighted': highlighted,
        'is-interactive': interactive,
      },
    ]"
    :aria-pressed="interactive ? !!selected : undefined"
    :aria-disabled="interactive && disabled ? true : undefined"
    :aria-label="`${card.name}, ${kindLabel(card.kind)}${hintLabel ? ', ' + hintLabel + ' no bloco' : ''}`"
    @click="interactive && !disabled && $emit('select', cardId)"
  >
    <div class="card__art">
      <img
        :class="{ 'is-scene': sceneArt }"
        :src="art"
        :alt="''"
        loading="lazy"
        draggable="false"
      />
    </div>
    <div class="card__body">
      <span class="card__name">{{ card.kind === 'suspect' ? card.shortName : card.name }}</span>
      <span class="card__kind label">
        <img :src="sealIcon" alt="" width="16" height="16" />
        {{ kindLabel(card.kind) }}
      </span>
    </div>
    <span v-if="hint" class="card__hint" :class="`hint--${hint}`" aria-hidden="true">
      {{ hint === 'nao_tem' ? '✗' : hint === 'tem' ? '✓' : '?' }}
    </span>
  </component>
</template>

<style scoped>
.card {
  --w: 132px;
  --kind: var(--accent);
  position: relative;
  display: flex;
  flex-direction: column;
  width: var(--w);
  aspect-ratio: 5 / 7;
  padding: 0;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-card);
  background: var(--surface-2);
  color: var(--text);
  text-align: left;
  overflow: hidden;
  box-shadow: var(--shadow-1);
  transition:
    transform var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out),
    border-color var(--dur-fast) var(--ease-out),
    opacity var(--dur-fast);
}
.card--suspect {
  --kind: var(--accuse);
}
.card--weapon {
  --kind: var(--text-muted);
}
.card--room {
  --kind: var(--info);
}
.card--xs {
  --w: 64px;
}
.card--sm {
  --w: 96px;
}
.card--lg {
  --w: 220px;
}
.card__art {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  background: var(--bg);
}
.card__art img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 20%;
}
.card--weapon .card__art img:not(.is-scene) {
  object-fit: contain;
  object-position: center;
  padding: 10%;
}
.card__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-2) var(--space-2) var(--space-2);
  border-top: 2px solid var(--kind);
  background: var(--surface-2);
}
.card__name {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 15px;
  line-height: 18px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.card--lg .card__name {
  font-size: 22px;
  line-height: 26px;
}
.card--xs .card__body,
.card--xs .card__kind {
  display: none;
}
.card--sm .card__kind img {
  display: none;
}
.card__kind {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--text-muted);
  font-size: 10px;
  letter-spacing: 0.12em;
}
.card--sm .card__name {
  font-size: 12px;
  line-height: 15px;
}
.card__hint {
  position: absolute;
  top: 6px;
  left: 6px;
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: var(--radius-full);
  corner-shape: round;
  background: var(--surface-1);
  border: 1px solid var(--border-strong);
  font-weight: 700;
  font-size: 13px;
}
.hint--nao_tem {
  color: var(--danger);
}
.hint--tem {
  color: var(--success);
}
.hint--talvez {
  color: var(--warning);
}
.is-interactive {
  cursor: pointer;
}
.is-interactive:hover:not(.is-disabled) {
  transform: translateY(-6px);
  box-shadow: var(--shadow-2);
}
.is-selected {
  border-color: var(--accent);
  box-shadow: var(--glow-accent);
  transform: translateY(-6px);
}
.is-highlighted {
  border-color: var(--accent);
  box-shadow: var(--glow-accent);
}
.is-disabled {
  opacity: 0.38;
  filter: grayscale(0.6);
  cursor: not-allowed;
}
</style>
