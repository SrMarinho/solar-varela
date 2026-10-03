<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

import EmptyState from '@/design-system/EmptyState.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useMatchStore } from '@/stores/match'

const match = useMatchStore()
const filter = ref<string>('all')
const list = ref<HTMLElement | null>(null)

const ACTOR_KEYS = ['player_id', 'suggester_id', 'refuter_id', 'winner_id']

const entries = computed(() =>
  match.events
    .filter((e) => e.text)
    .filter((e) => {
      if (filter.value === 'all') return true
      return ACTOR_KEYS.some((k) => e.data[k] === filter.value)
    })
    .map((e) => ({
      version: e.version,
      time: new Date(e.at * 1000).toLocaleTimeString('pt-BR', {
        hour: '2-digit',
        minute: '2-digit',
      }),
      text: e.text!,
      private: e.private,
    })),
)

watch(
  () => entries.value.length,
  async () => {
    await nextTick()
    list.value?.scrollTo({ top: list.value.scrollHeight })
  },
)
</script>

<template>
  <section class="log" aria-labelledby="log-title">
    <header class="log__header">
      <h2 id="log-title" class="label muted">Registro</h2>
      <label class="log__filter">
        <SvIcon name="filter" :size="16" />
        <span class="sr-only">Filtrar por jogador</span>
        <select v-model="filter">
          <option value="all">Todos</option>
          <option v-for="p in match.players" :key="p.player_id" :value="p.player_id">
            {{ p.name }}
          </option>
        </select>
      </label>
    </header>
    <ol v-if="entries.length" ref="list" class="log__list scroll">
      <li v-for="e in entries" :key="e.version" class="entry" :class="{ 'is-private': e.private }">
        <time class="mono subtle">{{ e.time }}</time>
        <span class="mono entry__text">
          <SvIcon v-if="e.private" name="lock" :size="14" label="Privado" />
          {{ e.text }}
        </span>
      </li>
    </ol>
    <EmptyState v-else image="no-log" text="Nada registrado ainda." />
  </section>
</template>

<style scoped>
.log {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  padding: var(--space-4);
}
.log__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-2);
}
.log__filter {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  color: var(--text-muted);
}
.log__filter select {
  max-width: 120px;
  min-height: 32px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  font-size: 13px;
}
.log__list {
  list-style: none;
  margin: 0;
  padding: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.entry {
  display: grid;
  grid-template-columns: 44px 1fr;
  gap: var(--space-2);
  font-size: 13px;
}
.entry .mono {
  font-size: 13px;
  line-height: 18px;
}
.entry__text {
  color: var(--text-muted);
}
.is-private .entry__text {
  color: var(--accent);
}
</style>
