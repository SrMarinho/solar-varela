<script setup lang="ts">
import { useClipboard } from '@vueuse/core'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import BaseButton from '@/design-system/BaseButton.vue'
import DecoDivider from '@/design-system/DecoDivider.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import AppHeader from '@/features/common/AppHeader.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'
import { useSessionStore } from '@/stores/session'

import RoomSettingsPanel from './RoomSettingsPanel.vue'

const match = useMatchStore()
const catalog = useCatalogStore()
const session = useSessionStore()
const router = useRouter()
const { copy, copied } = useClipboard({ legacy: true })

const view = computed(() => match.view!)
const me = computed(() => view.value.me)
const a = computed(() => view.value.affordances)
const seats = computed(() => {
  const list = [...view.value.players].sort((x, y) => x.seat - y.seat)
  return Array.from({ length: 6 }, (_, i) => list[i] ?? null)
})
const holderOf = computed(() => {
  const map = new Map<string, string>()
  for (const p of view.value.players) if (p.suspect_id) map.set(p.suspect_id, p.player_id)
  return map
})
const firstEmpty = computed(() => seats.value.findIndex((seat) => seat === null))
const BOT_LEVELS = [
  { value: 'facil', label: 'Fácil' },
  { value: 'normal', label: 'Normal' },
] as const
const botLabel = (level: string) => BOT_LEVELS.find((l) => l.value === level)?.label ?? level

function addBot(difficulty: 'facil' | 'normal') {
  void match.send({ type: 'AddBot', difficulty })
}

function removeBot(botId: string) {
  void match.send({ type: 'RemoveBot', bot_id: botId })
}

const readyCount = computed(() => view.value.players.filter((p) => p.ready).length)
const screenState = computed(() => {
  const n = view.value.players.length
  if (n < 3) return `Aguardando jogadores (${n}/3 mínimo)`
  if (readyCount.value < n) return `Aguardando prontos (${readyCount.value}/${n})`
  return me.value.is_host ? 'Tudo pronto. Inicie a partida.' : 'Aguardando o anfitrião iniciar…'
})

function pick(suspectId: string) {
  const holder = holderOf.value.get(suspectId)
  if (holder && holder !== me.value.player_id) return
  void match.send({
    type: 'PickSuspect',
    suspect_id: holder === me.value.player_id ? null : suspectId,
  })
}

async function leave() {
  await match.send({ type: 'LeaveMatch' })
  session.signOut()
  match.reset()
  await router.replace({ name: 'menu' })
}
</script>

<template>
  <div class="lobby">
    <AppHeader subtitle="Sala de espera" @leave="leave" />
    <main class="lobby__main">
      <section class="lobby__left">
        <div class="code panel">
          <span class="label muted">Código da sala</span>
          <div class="code__row">
            <span class="code__value mono" aria-label="Código da sala">{{ view.code }}</span>
            <BaseButton size="sm" variant="secondary" icon="copy" @click="copy(view.code)">
              {{ copied ? 'Copiado' : 'Copiar' }}
            </BaseButton>
          </div>
        </div>

        <div class="seats panel">
          <h2 class="label muted">Jogadores · {{ view.players.length }} de 6</h2>
          <ul>
            <li
              v-for="(seat, i) in seats"
              :key="seat?.player_id ?? `empty-${i}`"
              class="seat"
              :class="{ 'is-empty': !seat }"
            >
              <template v-if="seat">
                <SuspectAvatar :suspect-id="seat.suspect_id" :size="40" />
                <div class="seat__info">
                  <span class="seat__name">
                    {{ seat.name
                    }}<span v-if="seat.player_id === me.player_id" class="muted"> (você)</span>
                  </span>
                  <span class="body-sm muted">
                    <span v-if="seat.bot" class="seat__bot"
                      ><SvIcon name="add-bot" :size="14" /> {{ botLabel(seat.bot) }} ·
                    </span>
                    {{
                      seat.suspect_id
                        ? catalog.card(seat.suspect_id).name
                        : 'Escolhendo personagem…'
                    }}
                  </span>
                </div>
                <SvIcon
                  v-if="seat.is_host"
                  name="host"
                  :size="20"
                  label="Anfitrião"
                  class="accent"
                />
                <SvIcon
                  v-if="!seat.bot && seat.connection !== 'conectado'"
                  name="connection-lost"
                  :size="20"
                  label="Desconectado"
                  class="warn"
                />
                <span class="seat__status" :class="{ ready: seat.ready }">
                  <SvIcon :name="seat.ready ? 'ready' : 'not-ready'" :size="18" />
                  {{ seat.ready ? 'Pronto' : 'Aguardando' }}
                </span>
                <button
                  v-if="seat.bot && me.is_host"
                  class="seat__remove"
                  :aria-label="`Remover ${seat.name}`"
                  title="Remover bot"
                  :disabled="match.sending"
                  @click="removeBot(seat.player_id)"
                >
                  <SvIcon name="remove-player" :size="18" />
                </button>
              </template>
              <div v-else-if="me.is_host && i === firstEmpty" class="seat__add">
                <span class="body-sm subtle">Adicionar bot</span>
                <BaseButton
                  v-for="level in BOT_LEVELS"
                  :key="level.value"
                  size="sm"
                  variant="secondary"
                  icon="add-bot"
                  :disabled="match.sending"
                  @click="addBot(level.value)"
                >
                  {{ level.label }}
                </BaseButton>
              </div>
              <span v-else class="body-sm subtle">Assento livre</span>
            </li>
          </ul>
        </div>

        <p v-if="view.spectators?.length" class="body-sm muted spectators">
          <span class="label">Assistindo</span>
          {{ view.spectators.map((s) => s.name + (s.is_host ? ' (anfitrião)' : '')).join(', ') }}
        </p>

        <RoomSettingsPanel :settings="view.settings" :editable="a.can_update_settings" />
      </section>

      <section class="lobby__right">
        <h1 class="display-lg">
          {{ me.spectator ? 'Você vai assistir' : 'Escolha seu personagem' }}
        </h1>
        <p class="muted">
          {{
            me.spectator
              ? 'Sem lugar na mesa: você acompanha a partida. Numa mesa só de bots, vê tudo.'
              : 'Seis convidados estavam na casa. Um deles é o culpado.'
          }}
        </p>
        <DecoDivider />
        <div
          v-if="!me.spectator"
          class="suspects"
          role="radiogroup"
          aria-label="Personagens"
          data-tutorial="suspect"
        >
          <button
            v-for="suspect in catalog.suspects"
            :key="suspect.id"
            class="suspect"
            role="radio"
            :aria-checked="me.suspect_id === suspect.id"
            :aria-disabled="!!holderOf.get(suspect.id) && holderOf.get(suspect.id) !== me.player_id"
            :class="{
              'is-mine': me.suspect_id === suspect.id,
              'is-taken': !!holderOf.get(suspect.id) && holderOf.get(suspect.id) !== me.player_id,
            }"
            :style="{ '--sc': catalog.suspectColor(suspect.id) }"
            @click="pick(suspect.id)"
          >
            <img :src="`/assets/suspects/scene-${suspect.id}.webp`" alt="" class="suspect__art" />
            <span class="suspect__body">
              <span class="suspect__name">{{ suspect.name }}</span>
              <span class="body-sm suspect__state">
                <img
                  :src="`/assets/ui/icons/suspects/${suspect.id}.svg`"
                  alt=""
                  width="16"
                  height="16"
                />
                <template v-if="me.suspect_id === suspect.id">Você</template>
                <template v-else-if="holderOf.get(suspect.id)">{{
                  match.playerName(holderOf.get(suspect.id))
                }}</template>
                <template v-else>Disponível</template>
              </span>
            </span>
          </button>
        </div>

        <div class="lobby__cta">
          <p class="body-sm muted" role="status">{{ screenState }}</p>
          <div class="lobby__buttons">
            <BaseButton
              variant="ghost"
              size="lg"
              :loading="match.sending"
              @click="match.send({ type: 'SetSpectating', spectating: !me.spectator })"
            >
              {{ me.spectator ? 'Sentar à mesa' : 'Só assistir' }}
            </BaseButton>
            <BaseButton
              v-if="!me.spectator"
              :variant="me.ready ? 'secondary' : 'primary'"
              size="lg"
              :icon="me.ready ? 'not-ready' : 'ready'"
              :disabled="!a.can_set_ready"
              :reason="a.reasons.ready"
              :loading="match.sending"
              tutorial="ready"
              @click="match.send({ type: 'SetReady', ready: !me.ready })"
            >
              {{ me.ready ? 'Cancelar pronto' : 'Estou pronto' }}
            </BaseButton>
            <BaseButton
              v-if="me.is_host"
              variant="primary"
              size="lg"
              :disabled="!a.can_start"
              :reason="a.reasons.start"
              :loading="match.sending"
              tutorial="start"
              @click="match.send({ type: 'StartMatch' })"
            >
              Iniciar partida
            </BaseButton>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<style scoped>
.spectators {
  margin: 0;
}
.spectators .label {
  margin-right: 0.5em;
}
.lobby {
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
}
.lobby__main {
  flex: 1;
  display: grid;
  grid-template-columns: minmax(280px, 360px) 1fr;
  gap: var(--space-6);
  padding: var(--space-5);
  max-width: 1440px;
  width: 100%;
  margin: 0 auto;
}
.lobby__left {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.code {
  padding: var(--space-4);
}
.code__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-top: var(--space-2);
}
.code__value {
  font-size: 30px;
  line-height: 36px;
  letter-spacing: 0.25em;
  color: var(--accent);
}
.seats {
  padding: var(--space-4);
}
.seats ul {
  list-style: none;
  margin: var(--space-3) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.seat {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 56px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}
.seat.is-empty {
  border-style: dashed;
  justify-content: center;
}
.seat__info {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}
.seat__name {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.seat__status {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--text-subtle);
}
.seat__status.ready {
  color: var(--success);
}
.seat__bot {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--accent);
  vertical-align: -2px;
}
.seat__remove {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: none;
  color: var(--text-subtle);
  cursor: pointer;
}
.seat__remove:hover,
.seat__remove:focus-visible {
  border-color: var(--accuse);
  color: var(--accuse);
}
.seat__add {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
}
.accent {
  color: var(--accent);
}
.warn {
  color: var(--warning);
}
.lobby__right {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
}
.suspects {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}
.suspect {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-1);
  overflow: hidden;
  cursor: pointer;
  text-align: left;
  transition:
    border-color var(--dur-fast) var(--ease-out),
    transform var(--dur-base) var(--ease-out),
    box-shadow var(--dur-base) var(--ease-out);
}
.suspect:hover:not(.is-taken) {
  transform: translateY(-3px);
  border-color: var(--border-strong);
}
.suspect__art {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  object-position: center 22%;
}
.suspect__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-3);
  border-top: 2px solid var(--sc);
}
.suspect__name {
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 17px;
}
.suspect__state {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--text-muted);
}
.is-mine {
  border-color: var(--accent);
  box-shadow: var(--glow-accent);
}
.is-taken {
  cursor: not-allowed;
  opacity: 0.45;
  filter: grayscale(0.7);
}
.lobby__cta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  margin-top: var(--space-5);
  padding-top: var(--space-4);
  border-top: 1px solid var(--border);
}
.lobby__buttons {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}
/* Desktop: everything fits one screen (as in the mockup); cards shrink with the height. */
@media (min-width: 1200px) and (min-height: 640px) {
  .lobby {
    height: 100dvh;
    min-height: 0;
    overflow: hidden;
  }
  .lobby__main {
    min-height: 0;
    padding-bottom: var(--space-4);
  }
  .lobby__left {
    min-height: 0;
    overflow: auto;
  }
  .lobby__right {
    min-height: 0;
  }
  .suspects {
    flex: 1;
    min-height: 0;
    grid-template-rows: repeat(2, minmax(0, 1fr));
  }
  .suspect {
    min-height: 0;
  }
  .suspect__art {
    flex: 1;
    min-height: 0;
    aspect-ratio: auto;
  }
  .lobby__cta {
    margin-top: var(--space-3);
  }
}
@media (max-width: 1199px) {
  .lobby__main {
    grid-template-columns: 1fr;
  }
  .suspect__art {
    aspect-ratio: 16 / 10;
  }
  .lobby__cta {
    position: sticky;
    bottom: 0;
    z-index: 2;
    background: var(--bg);
    padding-bottom: var(--space-3);
  }
  .lobby__right {
    order: -1;
  }
}
@media (max-width: 767px) {
  .lobby__main {
    padding: var(--space-4);
  }
  .suspects {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-3);
  }
  .suspect__body {
    padding: var(--space-2);
  }
  .suspect__name {
    font-size: 15px;
  }
}
@media (max-width: 420px) {
  .lobby__main {
    padding: var(--space-3);
  }
  .lobby__buttons,
  .lobby__buttons > * {
    width: 100%;
  }
}
</style>
