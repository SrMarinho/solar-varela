<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api, ApiError } from '@/api/client'
import BaseButton from '@/design-system/BaseButton.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useMatchStore } from '@/stores/match'
import { useSessionStore } from '@/stores/session'
import { useTutorialStore } from '@/stores/tutorial'

import { TUTORIAL_SETTINGS, type TutorialStepId } from './tutorial'

interface Copy {
  eyebrow: string
  title: string
  body: string
  action?: string
}

const COPY: Record<TutorialStepId, Copy> = {
  'choose-suspect': {
    eyebrow: 'Preparação',
    title: 'Escolha seu personagem',
    body: 'Seu personagem define o peão que você moverá pelo Solar. A escolha não muda suas chances.',
  },
  'preparing-bots': {
    eyebrow: 'Preparação',
    title: 'Convidando dois investigadores',
    body: 'Estou preparando uma partida real contra dois bots fáceis.',
  },
  ready: {
    eyebrow: 'Preparação',
    title: 'Confirme que está pronto',
    body: 'Os bots já escolheram seus personagens. Marque-se como pronto para liberar o início.',
  },
  start: {
    eyebrow: 'Preparação',
    title: 'Abra o caso',
    body: 'Você é o anfitrião. Inicie a partida quando estiver pronto para receber suas cartas.',
  },
  intro: {
    eyebrow: 'O caso',
    title: 'Descubra três respostas',
    body: 'Uma pessoa, uma arma e um cômodo estão no envelope. Suas cartas e as cartas da mesa não podem ser a solução.',
    action: 'Entendi',
  },
  hand: {
    eyebrow: 'Informação privada',
    title: 'Conheça sua mão',
    body: 'Abra suas cartas. Elas são secretas e já aparecem descartadas automaticamente no seu bloco do detetive.',
    action: 'Continuar',
  },
  wait: {
    eyebrow: 'Mesa em movimento',
    title: 'Observe os outros jogadores',
    body: 'Quando não for sua vez, acompanhe os palpites e as refutações: cada resposta elimina possibilidades.',
  },
  refute: {
    eyebrow: 'Sua informação',
    title: 'Refute em segredo',
    body: 'Você possui uma carta citada no palpite. Mostre uma das opções destacadas somente a quem perguntou.',
  },
  roll: {
    eyebrow: 'Seu turno',
    title: 'Role os dados',
    body: 'Os dados determinam quantas casas você pode percorrer. O objetivo agora é chegar a um cômodo.',
  },
  move: {
    eyebrow: 'Seu turno',
    title: 'Escolha um destino',
    body: 'Casas alcançáveis brilham no tabuleiro. Entre em um cômodo se puder; caso contrário, aproxime-se de um.',
  },
  suggest: {
    eyebrow: 'Investigação',
    title: 'Faça um palpite',
    body: 'Um palpite testa suspeito e arma no cômodo atual. Ele coleta informação e nunca elimina você da partida.',
  },
  'await-refutation': {
    eyebrow: 'Investigação',
    title: 'Aguarde a resposta',
    body: 'Os jogadores são consultados em ordem. Se alguém tiver uma das três cartas, mostrará uma delas em segredo.',
  },
  'end-turn': {
    eyebrow: 'Exploração',
    title: 'Continue na próxima vez',
    body: 'Você ainda não chegou a um cômodo. Encerre a vez; o tutorial retomará quando seu próximo turno começar.',
  },
  notebook: {
    eyebrow: 'Dedução',
    title: 'Consulte o bloco',
    body: 'O bloco registra sua mão, cartas públicas e pistas recebidas. Marcas automáticas têm borda tracejada e continuam privadas.',
    action: 'Entendi o bloco',
  },
  lesson: {
    eyebrow: 'Primeira investigação concluída',
    title: 'Palpite não é acusação',
    body: 'Faça palpites para reunir pistas. Só acuse quando tiver certeza das três cartas: uma acusação errada pode eliminar você.',
    action: 'Continuar jogando',
  },
  'match-ended': {
    eyebrow: 'Caso encerrado',
    title: 'A partida terminou antes da lição',
    body: 'Você pode iniciar outra mesa tutorial e retomar desde a preparação.',
    action: 'Reiniciar tutorial',
  },
}

const match = useMatchStore()
const session = useSessionStore()
const tutorial = useTutorialStore()
const router = useRouter()
const provisioning = ref(false)
const provisionError = ref<string | null>(null)
const restarting = ref(false)

const active = computed(() => tutorial.isActive(match.view?.match_id ?? session.matchId))
const step = computed(() =>
  active.value && match.view ? tutorial.step(match.view, match.events) : null,
)
const copy = computed(() => (step.value ? COPY[step.value.id] : null))

async function provisionBots() {
  if (provisioning.value || !active.value || match.view?.phase !== 'lobby') return
  if (!match.me?.suspect_id) return
  provisioning.value = true
  provisionError.value = null
  try {
    while ((match.view?.players.filter((player) => player.bot).length ?? 0) < 2) {
      if (!(await match.send({ type: 'AddBot', difficulty: 'facil' }))) {
        provisionError.value = match.lastError?.reason ?? 'Não foi possível adicionar os bots.'
        break
      }
    }
  } finally {
    provisioning.value = false
  }
}

watch(
  () =>
    [active.value, match.view?.phase, match.me?.suspect_id, match.view?.players.length] as const,
  () => void provisionBots(),
  { immediate: true },
)

watch(
  () => match.events,
  (events) => {
    if (
      active.value &&
      events.some((event) => event.type === 'SuggestionMade' && event.data.player_id === match.myId)
    ) {
      tutorial.noteSuggestion()
    }
  },
  { immediate: true },
)

let highlighted: HTMLElement | null = null
function clearHighlight() {
  if (!highlighted) return
  highlighted.classList.remove('tutorial-target')
  highlighted.removeAttribute('aria-describedby')
  highlighted = null
}

watch(
  () => step.value?.target,
  async (target) => {
    clearHighlight()
    if (!target) return
    await nextTick()
    const candidates = document.querySelectorAll<HTMLElement>(`[data-tutorial="${target}"]`)
    highlighted = [...candidates].find((element) => element.offsetParent !== null) ?? null
    if (highlighted) {
      highlighted.classList.add('tutorial-target')
      highlighted.setAttribute('aria-describedby', 'tutorial-coach')
    }
  },
  { immediate: true, flush: 'post' },
)
onBeforeUnmount(clearHighlight)

function advance() {
  if (!step.value) return
  if (step.value.id === 'lesson') tutorial.complete()
  else if (step.value.id === 'match-ended') void restart()
  else tutorial.advance(step.value.id)
}

async function restart() {
  if (restarting.value) return
  restarting.value = true
  provisionError.value = null
  try {
    const credentials = await api.createMatch(session.playerName || 'Detetive', TUTORIAL_SETTINGS)
    match.reset()
    session.signIn(credentials)
    tutorial.start(credentials.match_id)
    await router.replace({ name: 'match', params: { matchId: credentials.match_id } })
  } catch (error) {
    provisionError.value =
      error instanceof ApiError ? error.reason : 'Não foi possível reiniciar o tutorial.'
  } finally {
    restarting.value = false
  }
}
</script>

<template>
  <aside
    v-if="active && step && copy"
    id="tutorial-coach"
    class="coach"
    aria-live="polite"
    aria-label="Tutorial"
  >
    <div class="coach__top">
      <span class="label accent"><SvIcon name="help" :size="16" /> Tutorial</span>
      <button class="coach__skip" type="button" @click="tutorial.stop">Pular</button>
    </div>
    <p class="label muted">{{ copy.eyebrow }}</p>
    <h2 class="subheading">{{ copy.title }}</h2>
    <p class="body-sm muted">{{ copy.body }}</p>
    <p v-if="provisionError" class="coach__error body-sm" role="alert">{{ provisionError }}</p>
    <div v-if="copy.action || provisionError" class="coach__actions">
      <BaseButton
        v-if="provisionError && step.id === 'preparing-bots'"
        size="sm"
        :loading="provisioning"
        @click="provisionBots"
      >
        Tentar novamente
      </BaseButton>
      <BaseButton
        v-if="copy.action"
        size="sm"
        variant="primary"
        :loading="restarting"
        @click="advance"
      >
        {{ copy.action }}
      </BaseButton>
    </div>
  </aside>
</template>

<style scoped>
.coach {
  position: fixed;
  z-index: 96;
  left: var(--space-4);
  bottom: var(--space-4);
  display: flex;
  width: min(390px, calc(100vw - 32px));
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--accent);
  border-radius: var(--radius-lg);
  background: color-mix(in srgb, var(--surface-2) 96%, transparent);
  box-shadow: var(--shadow-3), var(--glow-accent);
  backdrop-filter: blur(12px);
}
.coach__top,
.coach__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}
.coach__top .label {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
}
.coach__skip {
  min-height: 32px;
  padding: 0 var(--space-2);
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
.coach__error {
  color: var(--danger);
}
.coach__actions {
  justify-content: flex-end;
  margin-top: var(--space-1);
}
.accent {
  color: var(--accent);
}
:global(.tutorial-target) {
  position: relative;
  z-index: 70 !important;
  outline: 3px solid var(--accent) !important;
  outline-offset: 4px !important;
  box-shadow: var(--glow-accent) !important;
}
@media (max-width: 767px) {
  .coach {
    right: var(--space-2);
    bottom: var(--space-2);
    left: var(--space-2);
    width: auto;
  }
}
@media (prefers-reduced-motion: reduce) {
  :global(.tutorial-target) {
    scroll-behavior: auto;
  }
}
</style>
