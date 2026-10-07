<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { accountApi, ApiError } from '@/api/client'
import type { AccountMetrics, HistoryItem } from '@/api/types'
import BaseButton from '@/design-system/BaseButton.vue'
import { useAccountStore } from '@/stores/account'

const router = useRouter()
const accounts = useAccountStore()
const metrics = ref<AccountMetrics | null>(null)
const history = ref<HistoryItem[]>([])
const nextCursor = ref<number | null>(null)
const loading = ref(true)
const moreLoading = ref(false)
const error = ref('')
const resendMessage = ref('')

const percent = computed(() => Math.round((metrics.value?.win_rate ?? 0) * 100))

function duration(seconds: number) {
  const minutes = Math.round(seconds / 60)
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)}h ${minutes % 60}min`
}

async function load() {
  try {
    const [nextMetrics, nextHistory] = await Promise.all([accountApi.stats(), accountApi.history()])
    metrics.value = nextMetrics
    history.value = nextHistory.items
    nextCursor.value = nextHistory.next_cursor
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.reason : 'Não foi possível carregar o perfil.'
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (!nextCursor.value) return
  moreLoading.value = true
  try {
    const page = await accountApi.history(nextCursor.value)
    history.value.push(...page.items)
    nextCursor.value = page.next_cursor
  } finally {
    moreLoading.value = false
  }
}

async function resend() {
  await accountApi.resendVerification()
  resendMessage.value = 'Novo e-mail de confirmação enviado.'
}

async function logout() {
  await accounts.logout()
  await router.push({ name: 'menu' })
}

onMounted(load)
</script>

<template>
  <main class="profile">
    <header class="profile__header">
      <button class="profile__brand" @click="router.push({ name: 'menu' })">
        <img src="/assets/brand/logo-horizontal-dark.svg" alt="O Caso do Solar Varela" />
      </button>
      <BaseButton variant="ghost" @click="logout">Sair da conta</BaseButton>
    </header>
    <div class="profile__content">
      <section class="profile__intro">
        <div>
          <p class="label subtle">Perfil privado</p>
          <h1 class="display-lg">{{ accounts.account?.username }}</h1>
          <p class="muted">{{ accounts.account?.email }}</p>
        </div>
        <div v-if="accounts.account && !accounts.account.email_verified" class="verify panel">
          <div>
            <strong>Confirme seu e-mail</strong>
            <p class="body-sm muted">Será necessário para recuperação e futura ranqueada.</p>
          </div>
          <BaseButton size="sm" @click="resend">Reenviar</BaseButton>
          <span v-if="resendMessage" class="body-sm">{{ resendMessage }}</span>
        </div>
      </section>

      <p v-if="loading" class="muted">Carregando investigação…</p>
      <p v-else-if="error" class="error" role="alert">{{ error }}</p>
      <template v-else-if="metrics">
        <section class="stats" aria-label="Métricas da conta">
          <article class="stat panel">
            <strong>{{ metrics.matches }}</strong
            ><span>Partidas</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.wins }}</strong
            ><span>Vitórias</span>
          </article>
          <article class="stat panel">
            <strong>{{ percent }}%</strong><span>Aproveitamento</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.avg_turns }}</strong
            ><span>Turnos / partida</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.suggestions }}</strong
            ><span>Palpites</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.accusations_right }}</strong
            ><span>Acusações certas</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.cards_shown }}</strong
            ><span>Cartas mostradas</span>
          </article>
          <article class="stat panel">
            <strong>{{ metrics.squares_walked }}</strong
            ><span>Casas percorridas</span>
          </article>
        </section>

        <section class="history-section">
          <div>
            <p class="label subtle">Arquivo de casos</p>
            <h2 class="heading">Histórico de partidas</h2>
          </div>
          <div v-if="history.length" class="history">
            <article v-for="item in history" :key="item.result_id" class="history__item panel">
              <div class="history__result" :class="{ win: item.winner }">
                {{ item.winner ? 'Vitória' : 'Derrota' }}
              </div>
              <div>
                <strong>{{ item.mode === 'habilidades' ? 'Sexto Sentido' : 'Clássico' }}</strong>
                <p class="body-sm muted">
                  {{ new Date(item.finished_at * 1000).toLocaleString('pt-BR') }} ·
                  {{ duration(item.duration_seconds) }}
                </p>
              </div>
              <div class="history__numbers body-sm">
                <span>{{ item.metrics.turns ?? 0 }} turnos</span>
                <span>{{ item.metrics.suggestions ?? 0 }} palpites</span>
              </div>
            </article>
          </div>
          <div v-else class="empty panel">
            <strong>Nenhum caso arquivado</strong>
            <p class="muted">Partidas concluídas enquanto você estiver logado aparecerão aqui.</p>
          </div>
          <BaseButton v-if="nextCursor" :loading="moreLoading" @click="loadMore">
            Carregar mais
          </BaseButton>
        </section>
      </template>
    </div>
  </main>
</template>

<style scoped>
.profile {
  min-height: 100dvh;
  background: var(--bg);
}
.profile__header {
  min-height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 clamp(16px, 5vw, 64px);
  border-bottom: 1px solid var(--border);
}
.profile__brand {
  width: 210px;
  border: 0;
  background: none;
  cursor: pointer;
}
.profile__content {
  width: min(1080px, calc(100% - 32px));
  margin: 0 auto;
  padding: clamp(32px, 6vw, 72px) 0;
  display: grid;
  gap: var(--space-7);
}
.profile__intro {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: var(--space-5);
}
.verify {
  padding: var(--space-4);
  display: flex;
  align-items: center;
  gap: var(--space-4);
}
.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--space-3);
}
.stat {
  padding: var(--space-4);
  display: grid;
  gap: var(--space-1);
}
.stat strong {
  font-family: var(--font-display);
  font-size: 30px;
}
.stat span {
  color: var(--text-muted);
}
.history-section,
.history {
  display: grid;
  gap: var(--space-4);
}
.history__item {
  display: grid;
  grid-template-columns: 100px 1fr auto;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-4);
}
.history__result {
  color: var(--danger);
  font-weight: 700;
  text-transform: uppercase;
}
.history__result.win {
  color: var(--success);
}
.history__numbers {
  display: flex;
  gap: var(--space-4);
  color: var(--text-muted);
}
.empty {
  padding: var(--space-6);
}
.error {
  color: var(--danger);
}
@media (max-width: 760px) {
  .profile__intro,
  .verify {
    align-items: stretch;
    flex-direction: column;
  }
  .stats {
    grid-template-columns: repeat(2, 1fr);
  }
  .history__item {
    grid-template-columns: 1fr;
  }
  .history__numbers {
    flex-wrap: wrap;
  }
}
</style>
