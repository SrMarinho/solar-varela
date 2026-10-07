<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, ApiError } from '@/api/client'
import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import SvIcon from '@/design-system/SvIcon.vue'
import { useSettingsDialog } from '@/composables/useSettingsDialog'
import { TUTORIAL_SETTINGS } from '@/features/tutorial/tutorial'
import { useCatalogStore } from '@/stores/catalog'
import { useAccountStore } from '@/stores/account'
import { useMatchStore } from '@/stores/match'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'
import { useTutorialStore } from '@/stores/tutorial'

import RulesModal from '@/features/rules/RulesModal.vue'

import RainCanvas from './RainCanvas.vue'

const router = useRouter()
const route = useRoute()
const session = useSessionStore()
const catalog = useCatalogStore()
const account = useAccountStore()
const match = useMatchStore()
const preferences = usePreferencesStore()
const tutorial = useTutorialStore()
const { show: showSettings } = useSettingsDialog()
const rulesOpen = ref(false)

// The menu panel leans under the pointer, the side it hovers turning away in perspective,
// barely. Mouse only, and never with reduced motion.
const tilt = ref({ x: 0, y: 0 })
function lean(event: PointerEvent) {
  if (event.pointerType !== 'mouse' || preferences.reducedMotion) return
  const box = (event.currentTarget as HTMLElement).getBoundingClientRect()
  tilt.value = {
    x: ((event.clientX - box.left) / box.width - 0.5) * 2,
    y: ((event.clientY - box.top) / box.height - 0.5) * 2,
  }
}
function settle() {
  tilt.value = { x: 0, y: 0 }
}

type Dialog = 'create' | 'join' | 'tutorial' | null
const dialog = ref<Dialog>(null)
const name = ref(account.account?.username ?? session.playerName)
const code = ref(typeof route.query.codigo === 'string' ? route.query.codigo.toUpperCase() : '')
const spectator = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)
const connectionError = computed(() => !catalog.data || route.query.erro === 'conexao')

if (code.value) dialog.value = 'join'

const nameValid = computed(() => name.value.trim().length >= 1 && name.value.trim().length <= 24)
const codeValid = computed(() => /^[A-Z0-9]{6}$/.test(code.value))

function open(which: Exclude<Dialog, null>) {
  error.value = null
  dialog.value = which
}

async function submit() {
  if (!nameValid.value || (dialog.value === 'join' && !codeValid.value)) return
  loading.value = true
  error.value = null
  try {
    const creds =
      dialog.value === 'join'
        ? await api.joinMatch(code.value, name.value.trim(), spectator.value)
        : await api.createMatch(
            name.value.trim(),
            dialog.value === 'tutorial' ? TUTORIAL_SETTINGS : undefined,
          )
    session.playerName = name.value.trim()
    match.reset()
    session.signIn(creds)
    if (dialog.value === 'tutorial') tutorial.start(creds.match_id)
    else tutorial.stop()
    await router.push({ name: 'match', params: { matchId: creds.match_id } })
  } catch (e) {
    error.value = e instanceof ApiError ? e.reason : 'Não foi possível conectar.'
  } finally {
    loading.value = false
  }
}

async function retryConnection() {
  try {
    await catalog.ensureLoaded()
    await router.replace({ name: 'menu' })
  } catch {
    /* still offline */
  }
}
</script>

<template>
  <main class="menu">
    <div class="menu__bg" aria-hidden="true" />
    <RainCanvas />
    <section
      class="menu__content"
      :style="{ '--tx': tilt.x, '--ty': tilt.y }"
      @pointermove="lean"
      @pointerleave="settle"
    >
      <img
        class="menu__logo"
        src="/assets/brand/logo-empilhado-dark.svg"
        alt="O Caso do Solar Varela"
      />
      <p class="label menu__tagline">Rio de Janeiro · 1927 · 3–6 jogadores</p>

      <div class="menu__account">
        <template v-if="account.authenticated">
          <span class="body-sm"
            >Investigador: <strong>{{ account.account?.username }}</strong></span
          >
          <BaseButton size="sm" variant="ghost" @click="router.push({ name: 'profile' })">
            Perfil e histórico
          </BaseButton>
        </template>
        <template v-else>
          <span class="body-sm muted">Jogue como convidado ou salve seu histórico.</span>
          <BaseButton size="sm" variant="ghost" @click="router.push({ name: 'login' })">
            Entrar
          </BaseButton>
          <BaseButton size="sm" variant="ghost" @click="router.push({ name: 'register' })">
            Criar conta
          </BaseButton>
        </template>
      </div>

      <div v-if="connectionError" class="menu__error" role="alert">
        <SvIcon name="connection-lost" />
        <span>Sem conexão com o servidor.</span>
        <BaseButton size="sm" variant="secondary" @click="retryConnection"
          >Tentar de novo</BaseButton
        >
      </div>

      <nav class="menu__actions" aria-label="Menu principal">
        <BaseButton
          v-if="session.matchId"
          variant="primary"
          size="lg"
          block
          icon="back"
          @click="router.push({ name: 'match', params: { matchId: session.matchId } })"
        >
          Voltar à partida
        </BaseButton>
        <BaseButton
          :variant="session.matchId ? 'secondary' : 'primary'"
          size="lg"
          block
          :disabled="connectionError"
          @click="open('create')"
        >
          Criar sala
        </BaseButton>
        <BaseButton
          v-if="!tutorial.completedVersion"
          size="lg"
          block
          icon="help"
          :disabled="connectionError"
          @click="open('tutorial')"
        >
          Aprender jogando
        </BaseButton>
        <BaseButton size="lg" block icon="invite" :disabled="connectionError" @click="open('join')">
          Entrar com código
        </BaseButton>
        <div class="menu__row">
          <BaseButton variant="ghost" icon="help" @click="rulesOpen = true">Como jogar</BaseButton>
          <BaseButton variant="ghost" icon="info" @click="router.push({ name: 'modes' })">
            Modos de jogo
          </BaseButton>
          <BaseButton variant="ghost" icon="settings" @click="showSettings">
            Configurações
          </BaseButton>
        </div>
      </nav>
    </section>

    <AppModal
      :open="dialog !== null"
      :title="
        dialog === 'create'
          ? 'Criar sala'
          : dialog === 'tutorial'
            ? 'Aprender jogando'
            : 'Entrar com código'
      "
      :description="
        dialog === 'create'
          ? 'Você será o anfitrião da partida.'
          : dialog === 'tutorial'
            ? 'Uma partida guiada contra dois bots fáceis.'
            : 'Peça o código ao anfitrião.'
      "
      width="440px"
      @update:open="(v) => !v && (dialog = null)"
    >
      <form class="form" @submit.prevent="submit">
        <label v-if="!account.authenticated" class="field">
          <span class="label">Seu nome</span>
          <input
            v-model="name"
            maxlength="24"
            autocomplete="nickname"
            required
            placeholder="Como os outros vão te chamar"
          />
        </label>
        <p v-else class="signed-name">
          Você entrará como <strong>{{ account.account?.username }}</strong
          >.
        </p>
        <label v-if="dialog === 'join'" class="field">
          <span class="label">Código da sala</span>
          <input
            v-model="code"
            class="mono code-input"
            maxlength="6"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            required
            placeholder="ABC234"
            @input="code = code.toUpperCase().replace(/[^A-Z0-9]/g, '')"
          />
        </label>
        <label v-if="dialog === 'join'" class="check">
          <input v-model="spectator" type="checkbox" />
          <span>Só assistir (espectador, sem lugar na mesa)</span>
        </label>
        <p v-if="error" class="form__error" role="alert">{{ error }}</p>
        <BaseButton
          type="submit"
          variant="primary"
          block
          :loading="loading"
          :disabled="!nameValid || (dialog === 'join' && !codeValid)"
        >
          {{
            dialog === 'create'
              ? 'Criar e entrar'
              : dialog === 'tutorial'
                ? 'Começar tutorial'
                : 'Entrar na sala'
          }}
        </BaseButton>
      </form>
    </AppModal>
    <RulesModal v-model:open="rulesOpen" />
  </main>
</template>

<style scoped>
.check {
  display: flex;
  gap: var(--space-2, 8px);
  align-items: center;
  color: var(--text-muted);
  font-size: 0.9rem;
  cursor: pointer;
}
.menu {
  position: relative;
  min-height: 100dvh;
  display: grid;
  align-items: center;
  overflow: hidden;
  background: var(--bg);
}
.menu__bg {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(
      90deg,
      rgb(14 15 18 / 0.95) 0%,
      rgb(14 15 18 / 0.7) 40%,
      rgb(14 15 18 / 0.15) 100%
    ),
    url('/assets/backgrounds/rain-night.webp') center / cover no-repeat;
  filter: saturate(0.9);
}
.menu__content {
  position: relative;
  transform: perspective(1000px) rotateY(calc(var(--tx, 0) * 4deg))
    rotateX(calc(var(--ty, 0) * -4deg));
  transition: transform 0.5s cubic-bezier(0.2, 0.7, 0.2, 1);
  z-index: 1;
  width: min(420px, calc(100vw - 32px));
  margin-left: clamp(16px, 9vw, 160px);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.menu__logo {
  width: min(340px, 80vw);
  height: auto;
}
.menu__tagline {
  color: var(--text-muted);
}
.menu__account {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) 0;
}
.menu__actions {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  margin-top: var(--space-5);
}
.menu__row {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-2);
}
.menu__error {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--danger);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--danger) 12%, transparent);
}
.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.field .label {
  color: var(--text-muted);
}
.field input {
  min-height: var(--touch);
  padding: 0 var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-3);
}
.field input:focus-visible {
  border-color: var(--accent);
}
.code-input {
  font-size: 22px;
  letter-spacing: 0.3em;
  text-transform: uppercase;
}
.form__error {
  color: var(--danger);
  font-size: 14px;
}
.signed-name {
  padding: var(--space-3);
  border-left: 2px solid var(--accent);
  background: var(--surface-2);
}
@media (max-width: 767px) {
  .menu {
    align-items: end;
    padding-bottom: var(--space-7);
  }
  .menu__bg {
    background:
      linear-gradient(0deg, rgb(14 15 18 / 0.97) 25%, rgb(14 15 18 / 0.35) 100%),
      url('/assets/backgrounds/rain-night.webp') center / cover no-repeat;
  }
  .menu__content {
    margin: 0 auto;
  }
}
</style>
