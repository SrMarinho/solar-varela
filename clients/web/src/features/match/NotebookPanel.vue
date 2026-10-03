<script setup lang="ts">
import { computed, ref } from 'vue'

import type { Mark } from '@/api/types'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { ENVELOPE } from '@/domain/notebook'
import { useCatalogStore, type CardInfo } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { useNotebookStore } from '@/stores/notebook'
import { usePreferencesStore } from '@/stores/preferences'

const match = useMatchStore()
const catalog = useCatalogStore()
const notebook = useNotebookStore()
const preferences = usePreferencesStore()
const editingNote = ref<string | null>(null)

/** Who is known to hold a card (shown next to its name); the envelope is the only column. */
function holderOf(card: string) {
  const id = notebook.holder(card)
  return id ? match.playersById.get(id) : undefined
}

/** Players known not to hold the card, drawn as crossed-out minis while the holder is unknown. */
function excluded(card: string) {
  const me = match.myId
  return notebook
    .nonHolders(card)
    .filter((id) => id !== me)
    .map((id) => match.playersById.get(id))
    .filter((p) => !!p)
}

function holderTitle(card: CardInfo) {
  const holder = holderOf(card.id)
  return holder
    ? `${card.name} está com ${holder.name}. Clique para mudar.`
    : `Quem tem ${card.name}? Clique para marcar.`
}

/** "Bia tem uma de: …" constraints still open. */
const pendingClues = computed(() =>
  notebook.pending.map((clue) => ({
    key: `${clue.player}:${clue.cards.join(',')}`,
    player: match.playersById.get(clue.player),
    cards: clue.cards.map((id) => catalog.card(id).shortName),
  })),
)

const sections = computed(() => [
  { value: 'suspect', label: 'Suspeitos', cards: catalog.suspects },
  { value: 'weapon', label: 'Armas', cards: catalog.weapons },
  { value: 'room', label: 'Cômodos', cards: catalog.rooms },
])

const MARK: Record<Mark, { symbol: string; label: string }> = {
  vazio: { symbol: '', label: 'vazio' },
  nao_tem: { symbol: '✗', label: 'descartado' },
  tem: { symbol: '✓', label: 'confirmado' },
  talvez: { symbol: '?', label: 'suspeita' },
}

function cellLabel(card: CardInfo) {
  const cell = notebook.cell(card.id, ENVELOPE)
  const holder = holderOf(card.id)
  return `${card.name}, envelope: ${MARK[cell.mark].label}${cell.auto ? ' (automático)' : ''}${holder ? `, está com ${holder.name}` : ''}`
}
</script>

<template>
  <section class="notebook" aria-labelledby="nb-title">
    <header class="notebook__header">
      <div>
        <h2 id="nb-title" class="label">Bloco do detetive</h2>
        <p class="body-sm subtle">Privado · clique no envelope ou em "Com" para anotar</p>
      </div>
      <label class="auto">
        <input v-model="preferences.notebookAutoMark" type="checkbox" />
        <span class="body-sm">Auto</span>
      </label>
    </header>

    <div class="scroll grid-wrap">
      <table class="grid">
        <template v-for="section in sections" :key="section.value">
          <thead>
            <tr class="section-head">
              <th scope="col" class="section-title">{{ section.label }}</th>
              <th scope="col" class="holder-head label subtle">Com</th>
              <th scope="col" title="Envelope">
                <img src="/assets/ui/deco/monogram.svg" alt="Envelope" width="22" height="22" />
              </th>
            </tr>
          </thead>
          <tbody>
            <template v-for="card in section.cards" :key="card.id">
              <tr>
                <th scope="row" class="row-head">
                  <button
                    class="row-name"
                    :aria-expanded="editingNote === card.id"
                    @click="editingNote = editingNote === card.id ? null : card.id"
                  >
                    <span>{{ card.shortName }}</span>
                    <SvIcon
                      v-if="notebook.notes[card.id]"
                      name="edit-note"
                      :size="14"
                      label="Tem nota"
                    />
                  </button>
                </th>
                <td class="holder">
                  <button
                    class="holder__btn"
                    :title="holderTitle(card)"
                    :aria-label="holderTitle(card)"
                    @click="notebook.cycleHolder(card.id)"
                  >
                    <SuspectAvatar
                      v-if="holderOf(card.id)"
                      :suspect-id="holderOf(card.id)!.suspect_id"
                      :size="22"
                    />
                    <span v-else class="excluded" aria-hidden="true">
                      <span
                        v-for="p in excluded(card.id)"
                        :key="p!.player_id"
                        class="excluded__one"
                      >
                        <SuspectAvatar :suspect-id="p!.suspect_id" :size="14" dimmed />
                      </span>
                    </span>
                  </button>
                </td>
                <td>
                  <button
                    class="cell"
                    :class="[
                      `mark--${notebook.cell(card.id, ENVELOPE).mark}`,
                      { 'is-auto': notebook.cell(card.id, ENVELOPE).auto },
                    ]"
                    :aria-label="cellLabel(card)"
                    @click="notebook.cycle(card.id, ENVELOPE)"
                  >
                    {{ MARK[notebook.cell(card.id, ENVELOPE).mark].symbol }}
                  </button>
                </td>
              </tr>
              <tr v-if="editingNote === card.id">
                <td :colspan="3">
                  <label class="sr-only" :for="`note-${card.id}`">Nota sobre {{ card.name }}</label>
                  <input
                    :id="`note-${card.id}`"
                    class="note-input"
                    maxlength="280"
                    :value="notebook.notes[card.id] ?? ''"
                    placeholder="Nota livre…"
                    @input="notebook.setNote(card.id, ($event.target as HTMLInputElement).value)"
                  />
                </td>
              </tr>
            </template>
          </tbody>
        </template>
      </table>
    </div>

    <section v-if="pendingClues.length" class="clues" aria-label="Pistas pendentes">
      <h3 class="label subtle">Pistas pendentes</h3>
      <ul>
        <li v-for="clue in pendingClues" :key="clue.key" class="body-sm">
          <SuspectAvatar :suspect-id="clue.player?.suspect_id" :size="18" />
          <span
            ><b>{{ clue.player?.name }}</b> tem uma de: {{ clue.cards.join(', ') }}</span
          >
        </li>
      </ul>
    </section>

    <div class="legend body-sm" aria-hidden="true">
      <span><b class="mark--nao_tem">✗</b> Não está</span>
      <span><b class="mark--tem">✓</b> No envelope</span>
      <span><b class="mark--talvez">?</b> Suspeita</span>
    </div>
  </section>
</template>

<style scoped>
.notebook {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  height: 100%;
  min-height: 0;
  padding: var(--space-4);
}
.notebook__header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}
.auto {
  display: inline-flex;
  gap: var(--space-1);
  align-items: center;
  color: var(--text-muted);
}
.auto input {
  accent-color: var(--accent);
}
.section-head th {
  border-bottom: 1px solid var(--border-strong);
}
.grid thead:not(:first-of-type) .section-head th {
  padding-top: var(--space-4);
}
.section-title {
  text-align: left !important;
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 17px;
  color: var(--accent);
}
.grid-wrap {
  flex: 1;
  min-height: 0;
}
.grid {
  width: 100%;
  border-collapse: collapse;
}
.grid th,
.grid td {
  padding: 2px;
  text-align: center;
}
.grid thead th {
  padding: var(--space-2) 2px;
}
.grid thead th > * {
  margin: 0 auto;
}
.row-head {
  text-align: left !important;
}
.holder-head {
  width: 56px;
}
.holder {
  width: 56px;
}
.holder__btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  min-height: 30px;
  padding: 0;
  border: 1px dashed transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  cursor: pointer;
}
.holder__btn:hover {
  border-color: var(--border-strong);
}
.excluded {
  display: inline-flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 2px;
}
.excluded__one {
  position: relative;
  display: inline-flex;
  opacity: 0.6;
}
.excluded__one::after {
  content: '';
  position: absolute;
  left: -1px;
  right: -1px;
  top: 50%;
  border-top: 1.5px solid var(--danger);
  transform: rotate(-45deg);
}
.clues ul {
  list-style: none;
  margin: var(--space-2) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}
.clues li {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--text-muted);
}
.row-name {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  min-height: 32px;
  padding: 0 4px;
  border: 0;
  background: transparent;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}
.row-name span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.cell {
  width: 32px;
  height: 32px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  font-weight: 700;
  font-size: 15px;
  cursor: pointer;
}
.cell:hover {
  border-color: var(--border-strong);
}
.cell.is-auto {
  border-style: dashed;
  background: transparent;
}
.mark--nao_tem {
  color: var(--danger);
}
.mark--tem {
  color: var(--success);
}
.mark--talvez {
  color: var(--warning);
}
.note-input {
  width: 100%;
  min-height: 36px;
  padding: 0 var(--space-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
  font-size: 13px;
}
.legend {
  display: flex;
  gap: var(--space-4);
  color: var(--text-muted);
}
</style>
