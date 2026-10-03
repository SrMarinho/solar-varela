<script setup lang="ts">
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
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

const columns = computed(() => [
  ...notebook.columns.map((id) => ({ id, player: match.playersById.get(id) })),
  { id: ENVELOPE, player: undefined },
])

const tabs = computed(() => [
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

function columnLabel(column: { id: string; player?: { name: string } }) {
  return column.id === ENVELOPE ? 'Envelope' : (column.player?.name ?? '—')
}

function cellLabel(card: CardInfo, column: { id: string; player?: { name: string } }) {
  const cell = notebook.cell(card.id, column.id)
  return `${card.name}, ${columnLabel(column)}: ${MARK[cell.mark].label}${cell.auto ? ' (automático)' : ''}`
}
</script>

<template>
  <section class="notebook" aria-labelledby="nb-title">
    <header class="notebook__header">
      <div>
        <h2 id="nb-title" class="label">Bloco do detetive</h2>
        <p class="body-sm subtle">Anotações privadas · clique para alternar</p>
      </div>
      <label class="auto">
        <input v-model="preferences.notebookAutoMark" type="checkbox" />
        <span class="body-sm">Auto</span>
      </label>
    </header>

    <TabsRoot default-value="suspect" class="notebook__tabs">
      <TabsList class="tabs" aria-label="Categorias">
        <TabsTrigger v-for="tab in tabs" :key="tab.value" :value="tab.value" class="tab">{{
          tab.label
        }}</TabsTrigger>
      </TabsList>
      <TabsContent v-for="tab in tabs" :key="tab.value" :value="tab.value" class="scroll grid-wrap">
        <table class="grid">
          <thead>
            <tr>
              <th scope="col"><span class="sr-only">Carta</span></th>
              <th v-for="col in columns" :key="col.id" scope="col" :title="columnLabel(col)">
                <SuspectAvatar
                  v-if="col.player"
                  :suspect-id="col.player.suspect_id"
                  :size="22"
                  :label="col.player.name"
                />
                <img
                  v-else
                  src="/assets/ui/deco/monogram.svg"
                  alt="Envelope"
                  width="22"
                  height="22"
                />
              </th>
            </tr>
          </thead>
          <tbody>
            <template v-for="card in tab.cards" :key="card.id">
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
                <td v-for="col in columns" :key="col.id">
                  <button
                    class="cell"
                    :class="[
                      `mark--${notebook.cell(card.id, col.id).mark}`,
                      { 'is-auto': notebook.cell(card.id, col.id).auto },
                    ]"
                    :aria-label="cellLabel(card, col)"
                    @click="notebook.cycle(card.id, col.id)"
                  >
                    {{ MARK[notebook.cell(card.id, col.id).mark].symbol }}
                  </button>
                </td>
              </tr>
              <tr v-if="editingNote === card.id">
                <td :colspan="columns.length + 1">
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
        </table>
      </TabsContent>
    </TabsRoot>

    <div class="legend body-sm" aria-hidden="true">
      <span><b class="mark--nao_tem">✗</b> Descartado</span>
      <span><b class="mark--tem">✓</b> Confirmado</span>
      <span><b class="mark--talvez">?</b> Suspeita</span>
    </div>

    <label class="notes">
      <span class="label muted">Suas notas</span>
      <textarea
        class="mono"
        maxlength="2000"
        rows="4"
        :value="notebook.generalNotes"
        placeholder="Henrique foi visto perto da biblioteca…"
        @input="notebook.setGeneralNotes(($event.target as HTMLTextAreaElement).value)"
      />
    </label>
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
.notebook__tabs {
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}
.tabs {
  display: flex;
  border-bottom: 1px solid var(--border);
}
.tab {
  flex: 1;
  min-height: 40px;
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--text-muted);
  font-family: var(--font-display);
  font-size: 15px;
  cursor: pointer;
}
.tab[data-state='active'] {
  color: var(--accent);
  border-bottom-color: var(--accent);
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
.row-name {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 110px;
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
.notes {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.notes textarea {
  resize: vertical;
  padding: var(--space-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  font-size: 13px;
}
</style>
