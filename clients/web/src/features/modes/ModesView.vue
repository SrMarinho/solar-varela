<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BaseButton from '@/design-system/BaseButton.vue'
import DecoDivider from '@/design-system/DecoDivider.vue'
import { CLASSIC_STEPS } from '@/features/rules/classicSteps'
import { useCatalogStore } from '@/stores/catalog'

import SixthSenseGuide from './SixthSenseGuide.vue'

/**
 * Every game mode, side by side: what sets it apart and how it plays. The Sexto Sentido
 * also shows its ability cards. ``?modo=`` keeps the chosen mode in the address.
 */
const route = useRoute()
const router = useRouter()
const catalog = useCatalogStore()

const MODES = computed(() => [
  {
    id: 'classico',
    name: 'Clássico',
    tagline: 'O jogo de dedução de sempre, sem extras.',
    traits: ['3 a 6 detetives', 'Dados, palpites e refutações', 'Uma acusação por partida'],
  },
  {
    id: 'sexto-sentido',
    name: 'Sexto Sentido',
    tagline: 'As regras clássicas, mais habilidades pagas com Intuição.',
    traits: [
      `${catalog.abilities.size} habilidades em 5 categorias`,
      'Intuição: +1 por turno, até 6',
      'Acusação errada dá habilidade nova',
    ],
  },
])

const current = computed(() =>
  route.query.modo === 'sexto-sentido' ? 'sexto-sentido' : 'classico',
)
function pick(id: string) {
  void router.replace({ query: { ...route.query, modo: id } })
}
</script>

<template>
  <main class="modes">
    <div class="modes__bg" aria-hidden="true" />
    <div class="modes__content">
      <header class="modes__head">
        <BaseButton variant="ghost" icon="back" @click="router.push({ name: 'menu' })">
          Menu
        </BaseButton>
        <h1 class="display-lg">Modos de jogo</h1>
        <p class="muted">Escolhidos pelo anfitrião no lobby, antes de a partida começar.</p>
      </header>

      <div class="picker" role="tablist" aria-label="Modos de jogo">
        <button
          v-for="m in MODES"
          :key="m.id"
          type="button"
          role="tab"
          class="mode panel"
          :class="`mode--${m.id}`"
          :aria-selected="current === m.id"
          @click="pick(m.id)"
        >
          <span class="mode__name">{{ m.name }}</span>
          <span class="mode__tagline muted">{{ m.tagline }}</span>
          <ul class="mode__traits">
            <li v-for="t in m.traits" :key="t">{{ t }}</li>
          </ul>
        </button>
      </div>

      <DecoDivider />

      <section v-if="current === 'classico'" role="tabpanel" aria-label="Clássico">
        <ol class="steps">
          <li v-for="step in CLASSIC_STEPS" :key="step.title" class="step panel">
            <h2>{{ step.title }}</h2>
            <p class="muted">{{ step.text }}</p>
          </li>
        </ol>
      </section>
      <section v-else role="tabpanel" aria-label="Sexto Sentido">
        <p class="muted lead">
          Tudo do Clássico continua valendo. Por cima disso, cada detetive guarda até três
          habilidades secretas e as ativa pagando Intuição.
        </p>
        <SixthSenseGuide />
      </section>
    </div>
  </main>
</template>

<style scoped>
.modes {
  position: relative;
  min-height: 100dvh;
  background: var(--bg);
}
.modes__bg {
  position: fixed;
  inset: 0;
  background:
    linear-gradient(rgb(14 15 18 / 0.88), rgb(14 15 18 / 0.97)),
    url('/assets/backgrounds/rain-night.webp') center / cover no-repeat;
}
.modes__content {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  width: min(1100px, 100%);
  margin: 0 auto;
  padding: var(--space-5) var(--space-4) var(--space-7);
}
.modes__head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-2);
}
.modes__head h1,
.modes__head p {
  margin: 0;
}
.picker {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: var(--space-4);
}
.mode {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--border-strong);
  text-align: left;
  color: inherit;
  cursor: pointer;
  transition:
    border-color var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out);
}
.mode[aria-selected='true'] {
  border-color: var(--accent);
  box-shadow: inset 0 0 0 1px var(--accent);
}
.mode--sexto-sentido[aria-selected='true'] {
  border-color: #9a6bc4;
  box-shadow:
    inset 0 0 0 1px #9a6bc4,
    0 0 24px rgb(154 107 196 / 0.25);
}
.mode__name {
  font: 700 24px/1.1 var(--font-display);
  color: var(--accent);
}
.mode--sexto-sentido .mode__name {
  color: #c4a3e0;
}
.mode__traits {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin: var(--space-1) 0 0;
  padding: 0;
  list-style: none;
}
.mode__traits li {
  padding: 2px var(--space-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 12px;
  color: var(--text-muted);
}
.steps {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--space-4);
  margin: 0;
  padding: 0;
  list-style: none;
}
.step {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
}
.step h2 {
  margin: 0;
  font-family: var(--font-display);
  color: var(--accent);
}
.step p,
.lead {
  margin: 0;
}
.lead {
  margin-bottom: var(--space-4);
}
</style>
