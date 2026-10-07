<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import AbilityCard from '@/features/abilities/AbilityCard.vue'
import { useCatalogStore } from '@/stores/catalog'

import { CATEGORIES, RULES } from './sixthSense'

/**
 * The "Sexto Sentido" mode explained: how it plays and every ability that can be dealt,
 * as the illustrated cards themselves, filterable by category.
 */
const props = withDefaults(defineProps<{ tab?: 'rules' | 'abilities' }>(), { tab: 'rules' })

const catalog = useCatalogStore()
const current = ref<'rules' | 'abilities'>(props.tab)
watch(
  () => props.tab,
  (tab) => (current.value = tab),
)
const category = ref<string | null>(null)

const all = computed(() => [...catalog.abilities.values()])
const shown = computed(() =>
  all.value.filter((a) => category.value === null || a.category === category.value),
)
const count = (id: string) => all.value.filter((a) => a.category === id).length
</script>

<template>
  <div class="guide">
    <div class="tabs" role="tablist">
      <button
        type="button"
        role="tab"
        class="tab"
        :aria-selected="current === 'rules'"
        @click="current = 'rules'"
      >
        Como jogar
      </button>
      <button
        type="button"
        role="tab"
        class="tab"
        :aria-selected="current === 'abilities'"
        @click="current = 'abilities'"
      >
        Trunfos <span class="muted">({{ all.length }})</span>
      </button>
    </div>

    <ol v-if="current === 'rules'" class="rules" role="tabpanel">
      <li v-for="r in RULES" :key="r.title" class="rule panel">
        <h3>{{ r.title }}</h3>
        <p class="muted">{{ r.text }}</p>
      </li>
    </ol>

    <div v-else class="abilities" role="tabpanel">
      <div class="filters">
        <button
          type="button"
          class="filter"
          :aria-pressed="category === null"
          @click="category = null"
        >
          Todos
        </button>
        <button
          v-for="c in CATEGORIES"
          :key="c.id"
          type="button"
          class="filter"
          :class="`filter--${c.id}`"
          :aria-pressed="category === c.id"
          @click="category = c.id"
        >
          {{ c.label }} <span class="muted">{{ count(c.id) }}</span>
        </button>
      </div>
      <ul class="grid">
        <li v-for="a in shown" :key="a.id">
          <AbilityCard :ability-id="a.id" />
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.guide {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.tabs {
  display: flex;
  gap: var(--space-2);
  border-bottom: 1px solid var(--border);
}
.tab {
  padding: var(--space-2) var(--space-3);
  border: 0;
  border-bottom: 2px solid transparent;
  background: none;
  color: var(--text-muted);
  font-weight: 600;
  cursor: pointer;
}
.tab[aria-selected='true'] {
  border-bottom-color: var(--accent);
  color: var(--accent);
}
.rules {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}
.rule {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
}
.rule h3 {
  margin: 0;
  font-family: var(--font-display);
  color: var(--accent);
}
.rule p {
  margin: 0;
}
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}
.filter {
  min-height: 32px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: transparent;
  cursor: pointer;
  font-size: 13px;
}
.filter[aria-pressed='true'] {
  border-color: var(--accent);
  color: var(--accent);
  box-shadow: inset 0 0 0 1px var(--accent);
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--space-4);
  margin: 0;
  padding: var(--space-2) 0 0;
  list-style: none;
}
/* Narrow columns: the card drops its fixed 5:7 shape and grows to the row's height, so
   long descriptions and the footer are never cut off. */
.grid > li {
  display: flex;
}
.grid :deep(.ability.has-art) {
  flex: 1;
  aspect-ratio: auto;
}
.grid :deep(.ability__title h3) {
  white-space: normal;
}
</style>
