<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { ApiError, api } from '@/api/client'
import type { MatchReport, PlayerReport } from '@/api/types'
import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean] }>()

const match = useMatchStore()
const catalog = useCatalogStore()

const report = ref<MatchReport | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  const id = match.view?.match_id
  if (!id || loading.value) return
  loading.value = true
  error.value = null
  try {
    report.value = await api.report(id)
  } catch (e) {
    error.value = e instanceof ApiError ? e.reason : 'Não foi possível carregar o relatório.'
  } finally {
    loading.value = false
  }
}

// A finished match never changes: fetch once, the first time it is opened.
watch(
  () => props.open,
  (open) => {
    if (open && !report.value) void load()
  },
  { immediate: true },
)

const byId = computed(() => new Map(report.value?.players.map((p) => [p.player_id, p]) ?? []))
const nameOf = (id: string | null | undefined) =>
  id ? (id === match.myId ? 'Você' : (byId.value.get(id)?.name ?? '—')) : '—'

function duration(seconds: number): string {
  const total = Math.round(seconds)
  const m = Math.floor(total / 60)
  const s = total % 60
  return m ? `${m}min ${String(s).padStart(2, '0')}s` : `${s}s`
}
const secs = (value: number | null | undefined) => (value == null ? '—' : `${value.toFixed(1)}s`)

const abilitiesMode = computed(() => report.value?.mode === 'habilidades')

const summaryCards = computed(() => {
  const s = report.value?.summary
  if (!s) return []
  const top = report.value?.most_used_ability
  const abilities = abilitiesMode.value
    ? [
        {
          label: 'Habilidades usadas',
          value: String(s.abilities_used ?? 0),
          hint: `${s.intuition_spent ?? 0} de Intuição gasta`,
        },
        ...(top
          ? [
              {
                label: 'Mais usada',
                value: catalog.ability(top.card_id).name,
                hint: `${top.count}×`,
              },
            ]
          : []),
        {
          label: 'Barradas',
          value: String(s.abilities_blocked ?? 0),
          hint: `${s.second_chances ?? 0} segunda${s.second_chances === 1 ? '' : 's'} chance${s.second_chances === 1 ? '' : 's'}`,
        },
      ]
    : []
  return [
    { label: 'Duração', value: duration(s.duration_seconds) },
    { label: 'Turnos', value: String(s.turns), hint: `${s.rounds} rodadas` },
    {
      label: 'Turno médio',
      value: secs(s.avg_turn_seconds),
      hint: s.longest_turn_seconds
        ? `maior ${secs(s.longest_turn_seconds)} · ${nameOf(s.longest_turn_player_id)}`
        : undefined,
    },
    {
      label: 'Palpites',
      value: String(s.suggestions),
      hint: `${s.unrefuted} sem refutação`,
    },
    { label: 'Refutação automática', value: String(s.auto_reveals) },
    {
      label: 'Acusações',
      value: `${s.accusations_right} certa${s.accusations_right === 1 ? '' : 's'}`,
      hint: `${s.accusations_wrong} errada${s.accusations_wrong === 1 ? '' : 's'}`,
    },
    { label: 'Tempos esgotados', value: String(s.timeouts) },
    ...abilities,
  ]
})

function role(p: PlayerReport): string {
  if (p.bot) return `Bot ${p.bot === 'facil' ? 'Fácil' : 'Normal'}`
  if (p.bot_took_over) return 'Assumido por bot'
  return 'Pessoa'
}

function accusation(p: PlayerReport): string {
  if (p.accusation === 'certa') return 'Certa'
  if (p.accusation === 'errada') return 'Errada'
  return '—'
}

type Column = { key: keyof PlayerReport; label: string; title: string }

const ABILITY_COLUMNS: Column[] = [
  { key: 'abilities_used', label: 'Habilidades', title: 'Habilidades usadas' },
  { key: 'intuition_spent', label: 'Intuição gasta', title: 'Pontos de Intuição gastos' },
  { key: 'ability_clues', label: 'Pistas', title: 'Respostas obtidas por habilidades' },
  { key: 'targeted', label: 'Alvo', title: 'Habilidades usadas contra este jogador' },
  { key: 'blocks', label: 'Barrou', title: 'Habilidades de outros que ele barrou' },
]

const BASE_COLUMNS: Column[] = [
  { key: 'turns', label: 'Turnos', title: 'Turnos jogados' },
  { key: 'avg_turn_seconds', label: 'Turno médio', title: 'Tempo médio por turno' },
  { key: 'suggestions', label: 'Palpites', title: 'Palpites feitos' },
  { key: 'unrefuted', label: 'Sem refutação', title: 'Palpites que ninguém refutou' },
  { key: 'cards_received', label: 'Cartas vistas', title: 'Cartas mostradas a este jogador' },
  { key: 'cards_shown', label: 'Cartas mostradas', title: 'Cartas que ele mostrou a outros' },
  { key: 'could_not_refute', label: 'Não refutou', title: 'Vezes em que não pôde refutar' },
  { key: 'squares_walked', label: 'Casas', title: 'Casas andadas' },
  { key: 'dice_avg', label: 'Dados', title: 'Média dos dados' },
  { key: 'passages', label: 'Passagens', title: 'Passagens secretas usadas' },
  { key: 'summoned', label: 'Convocado', title: 'Vezes que o peão foi chamado por palpite' },
  { key: 'timeouts', label: 'Tempo esgotado', title: 'Turnos que estouraram o tempo' },
]

const columns = computed(() =>
  abilitiesMode.value ? [...BASE_COLUMNS, ...ABILITY_COLUMNS] : BASE_COLUMNS,
)

function cell(p: PlayerReport, key: keyof PlayerReport): string {
  const value = p[key]
  if (value == null) return '—'
  if (key === 'avg_turn_seconds') return secs(value as number)
  if (key === 'dice_avg') return (value as number).toFixed(1)
  return String(value)
}

const discovery = computed(() =>
  (report.value?.envelope_discovery ?? []).map((d) => ({
    ...d,
    name: catalog.card(d.card_id).name,
    text:
      d.first_suggested_turn == null
        ? 'nunca entrou num palpite'
        : `1º palpite no turno ${d.first_suggested_turn} · ${d.times_suggested}×`,
  })),
)

function close() {
  emit('update:open', false)
}
</script>

<template>
  <AppModal
    :open="open"
    title="Relatório da partida"
    description="Números da investigação e as mãos de todos, reveladas ao fim do caso."
    tone="dark"
    width="1040px"
    @update:open="emit('update:open', $event)"
  >
    <p v-if="loading && !report" class="muted state">Carregando relatório…</p>
    <div v-else-if="error && !report" class="state" role="alert">
      <p>{{ error }}</p>
      <BaseButton size="sm" @click="load">Tentar de novo</BaseButton>
    </div>

    <div v-else-if="report" class="report">
      <section aria-labelledby="r-summary">
        <h2 id="r-summary" class="label muted">Resumo</h2>
        <ul class="stats">
          <li v-for="c in summaryCards" :key="c.label" class="stat">
            <span class="stat__label">{{ c.label }}</span>
            <strong class="stat__value">{{ c.value }}</strong>
            <span v-if="c.hint" class="stat__hint">{{ c.hint }}</span>
          </li>
        </ul>
      </section>

      <section v-if="report.highlights.length" aria-labelledby="r-highlights">
        <h2 id="r-highlights" class="label muted">Destaques</h2>
        <ul class="highlights">
          <li v-for="h in report.highlights" :key="h.key" class="highlight">
            <SuspectAvatar :suspect-id="byId.get(h.player_id)?.suspect_id ?? null" :size="36" />
            <div>
              <span class="highlight__title">{{ h.title }}</span>
              <span class="highlight__who">{{ nameOf(h.player_id) }}</span>
              <span class="highlight__value">{{ h.value }}</span>
            </div>
          </li>
        </ul>
      </section>

      <section aria-labelledby="r-players">
        <h2 id="r-players" class="label muted">Por jogador</h2>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th scope="col">Jogador</th>
                <th scope="col">Acusação</th>
                <th v-for="col in columns" :key="col.key" scope="col" :title="col.title">
                  {{ col.label }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="p in report.players"
                :key="p.player_id"
                :class="{ 'is-winner': p.winner, 'is-me': p.player_id === match.myId }"
              >
                <th scope="row">
                  <span class="who">
                    <SuspectAvatar :suspect-id="p.suspect_id" :size="28" />
                    <span>
                      <span class="who__name">{{ p.name }}</span>
                      <span class="who__role">{{ role(p) }}</span>
                    </span>
                  </span>
                </th>
                <td :class="`acc acc--${p.accusation ?? 'none'}`">{{ accusation(p) }}</td>
                <td v-for="col in columns" :key="col.key">{{ cell(p, col.key) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="abilitiesMode" aria-labelledby="r-abilities">
        <h2 id="r-abilities" class="label muted">Habilidades</h2>
        <div class="kits">
          <div v-for="p in report.players" :key="p.player_id" class="kit">
            <p class="kit__who">
              {{ nameOf(p.player_id) }}
              <span class="muted">
                · {{ p.abilities_used ?? 0 }} uso{{ p.abilities_used === 1 ? '' : 's' }} ·
                {{ p.intuition_spent ?? 0 }} INT
              </span>
            </p>
            <ul class="kit__list">
              <li
                v-for="a in p.abilities ?? []"
                :key="a.ability_id"
                class="kit__item"
                :class="{ 'is-idle': !a.uses }"
                :title="`${catalog.ability(a.ability_id).name}: ${catalog.ability(a.ability_id).description}`"
              >
                <img :src="`/assets/abilities/${a.ability_id}.webp`" alt="" draggable="false" />
                <span class="kit__name">{{ catalog.ability(a.ability_id).name }}</span>
                <span class="kit__uses">{{ a.uses ? `${a.uses}×` : 'não usada' }}</span>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <section aria-labelledby="r-hands">
        <h2 id="r-hands" class="label muted">Mãos reveladas</h2>
        <div class="hands">
          <div v-for="p in report.players" :key="p.player_id" class="hand">
            <p class="hand__who">{{ nameOf(p.player_id) }}</p>
            <div class="hand__cards">
              <GameCard v-for="card in p.hand" :key="card" :card-id="card" size="xs" />
            </div>
          </div>
          <div v-if="report.public_cards.length" class="hand">
            <p class="hand__who">Cartas públicas</p>
            <div class="hand__cards">
              <GameCard v-for="card in report.public_cards" :key="card" :card-id="card" size="xs" />
            </div>
          </div>
        </div>
      </section>

      <section aria-labelledby="r-investigation">
        <h2 id="r-investigation" class="label muted">Investigação</h2>
        <ul class="facts">
          <li v-for="d in discovery" :key="d.card_id">
            <strong>{{ d.name }}</strong> <span class="muted">— {{ d.text }}</span>
          </li>
          <li v-if="report.most_suggested">
            Carta mais citada:
            <strong>{{ catalog.card(report.most_suggested.card_id).name }}</strong>
            <span class="muted">· {{ report.most_suggested.count }}×</span>
          </li>
          <li v-if="report.most_used_ability">
            Habilidade mais usada:
            <strong>{{ catalog.ability(report.most_used_ability.card_id).name }}</strong>
            <span class="muted">· {{ report.most_used_ability.count }}×</span>
          </li>
          <li v-if="report.most_visited_room">
            Cômodo mais visitado:
            <strong>{{ catalog.card(report.most_visited_room.card_id).name }}</strong>
            <span class="muted">· {{ report.most_visited_room.count }}×</span>
          </li>
        </ul>
      </section>

      <section aria-labelledby="r-timeline">
        <h2 id="r-timeline" class="label muted">Linha do tempo</h2>
        <ol class="timeline">
          <li v-for="(t, i) in report.timeline" :key="i" :class="`tl tl--${t.kind}`">
            <span class="tl__when mono">T{{ t.turn }} · {{ duration(t.seconds) }}</span>
            <span>{{ t.text }}</span>
          </li>
        </ol>
      </section>
    </div>

    <template #footer>
      <BaseButton variant="primary" @click="close">Fechar</BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
.state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-6) 0;
}
.report {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}
section h2 {
  margin: 0 0 var(--space-2);
}
ul,
ol {
  margin: 0;
  padding: 0;
  list-style: none;
}
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(124px, 1fr));
  gap: var(--space-2);
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-1);
}
.stat__label,
.stat__hint {
  font-size: 12px;
  color: var(--text-muted);
}
.stat__value {
  font-size: 20px;
  color: var(--accent);
}
.highlights {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.highlight {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-1);
}
.highlight div {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}
.highlight__title {
  font-size: 12px;
  color: var(--accent);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.highlight__who {
  font-weight: 600;
}
.highlight__value {
  font-size: 12px;
  color: var(--text-muted);
}
.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}
.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  white-space: nowrap;
}
.table th,
.table td {
  padding: var(--space-2);
  border-bottom: 1px solid var(--border);
  text-align: center;
}
.table thead th {
  font-weight: 500;
  color: var(--text-muted);
  font-size: 12px;
  cursor: help;
}
.table th[scope='row'] {
  text-align: left;
  position: sticky;
  left: 0;
  background: var(--bg);
}
.table tr.is-winner th[scope='row'],
.table tr.is-winner td {
  background: color-mix(in srgb, var(--accent) 12%, var(--bg));
}
.who {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
.who > span {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}
.who__name {
  font-weight: 600;
}
.who__role {
  font-size: 11px;
  color: var(--text-subtle);
}
.is-me .who__name::after {
  content: ' (você)';
  font-weight: 400;
  color: var(--text-muted);
}
.acc--certa {
  color: var(--success);
  font-weight: 600;
}
.acc--errada {
  color: var(--danger);
  font-weight: 600;
}
.hands {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: var(--space-3);
}
.hand__who {
  margin: 0 0 var(--space-1);
  font-weight: 600;
  font-size: 13px;
}
.hand__cards {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}
.facts .muted {
  margin-left: 0.3em;
}
.facts {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}
.timeline {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  border-left: 2px solid var(--border);
  padding-left: var(--space-3);
}
.tl {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.tl__when {
  color: var(--text-subtle);
  font-size: 12px;
  min-width: 112px;
}
.tl--won {
  color: var(--accent);
  font-weight: 600;
}
.tl--failed {
  color: var(--danger);
}
.tl--ability {
  color: #c4a3e0;
}
.tl--blocked,
.tl--forgiven {
  color: var(--info);
}
.kits {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: var(--space-3);
}
.kit__who {
  margin: 0 0 var(--space-1);
  font-weight: 600;
  font-size: 13px;
}
.kit__who .muted {
  font-weight: 400;
}
.kit__list {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.kit__item {
  display: flex;
  flex-direction: column;
  width: 84px;
  gap: 2px;
  font-size: 11px;
  line-height: 1.2;
}
.kit__item img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border: 1px solid var(--border-strong);
  border-radius: 4px;
}
.kit__item.is-idle img {
  filter: grayscale(1);
  opacity: 0.5;
}
.kit__name {
  font-weight: 600;
}
.kit__uses {
  color: var(--accent);
}
.kit__item.is-idle .kit__uses {
  color: var(--text-subtle);
}
</style>
