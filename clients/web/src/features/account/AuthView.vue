<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import { accountApi, ApiError } from '@/api/client'
import BaseButton from '@/design-system/BaseButton.vue'
import { useAccountStore } from '@/stores/account'

const props = defineProps<{ mode: 'login' | 'register' | 'forgot' }>()
const router = useRouter()
const accounts = useAccountStore()
const email = ref('')
const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const sent = ref(false)

const title = computed(() => {
  if (props.mode === 'register') return 'Criar conta'
  if (props.mode === 'forgot') return 'Recuperar senha'
  return 'Entrar'
})

async function submit() {
  loading.value = true
  error.value = ''
  try {
    if (props.mode === 'register') {
      await accounts.register(email.value, username.value, password.value)
      await router.push({ name: 'profile' })
    } else if (props.mode === 'forgot') {
      await accountApi.forgotPassword(email.value)
      sent.value = true
    } else {
      await accounts.login(email.value, password.value)
      await router.push({ name: 'profile' })
    }
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.reason : 'Não foi possível conectar.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="account-screen">
    <section class="account-card panel">
      <button class="brand" aria-label="Voltar ao menu" @click="router.push({ name: 'menu' })">
        <img src="/assets/brand/logo-horizontal-dark.svg" alt="O Caso do Solar Varela" />
      </button>
      <div>
        <p class="label subtle">Conta do jogador</p>
        <h1 class="heading">{{ title }}</h1>
      </div>
      <p v-if="sent" class="notice" role="status">
        Se o e-mail estiver cadastrado, enviaremos as instruções de recuperação.
      </p>
      <form v-else class="account-form" @submit.prevent="submit">
        <label class="field">
          <span class="label">E-mail</span>
          <input v-model.trim="email" type="email" autocomplete="email" maxlength="254" required />
        </label>
        <label v-if="mode === 'register'" class="field">
          <span class="label">Apelido público</span>
          <input
            v-model.trim="username"
            autocomplete="username"
            minlength="3"
            maxlength="24"
            pattern="[A-Za-z0-9_]+"
            required
          />
          <small>3–24 letras, números ou _</small>
        </label>
        <label v-if="mode !== 'forgot'" class="field">
          <span class="label">Senha</span>
          <input
            v-model="password"
            type="password"
            :autocomplete="mode === 'register' ? 'new-password' : 'current-password'"
            :minlength="mode === 'register' ? 10 : 1"
            maxlength="128"
            required
          />
          <small v-if="mode === 'register'">Use pelo menos 10 caracteres.</small>
        </label>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <BaseButton type="submit" variant="primary" block :loading="loading">
          {{ mode === 'register' ? 'Criar conta' : mode === 'forgot' ? 'Enviar link' : 'Entrar' }}
        </BaseButton>
      </form>
      <nav class="account-links">
        <RouterLink v-if="mode !== 'login'" :to="{ name: 'login' }">Já tenho conta</RouterLink>
        <RouterLink v-if="mode !== 'register'" :to="{ name: 'register' }">Criar conta</RouterLink>
        <RouterLink v-if="mode === 'login'" :to="{ name: 'forgot-password' }">
          Esqueci minha senha
        </RouterLink>
      </nav>
    </section>
  </main>
</template>

<style scoped>
.account-screen {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: radial-gradient(circle at top, var(--surface-3), var(--bg) 55%);
}
.account-card {
  width: min(460px, 100%);
  padding: clamp(24px, 5vw, 40px);
  display: grid;
  gap: var(--space-5);
  box-shadow: var(--shadow-2);
}
.brand {
  width: 210px;
  border: 0;
  padding: 0;
  background: none;
  cursor: pointer;
}
.account-form,
.field {
  display: grid;
  gap: var(--space-2);
}
.account-form {
  gap: var(--space-4);
}
.field input {
  min-height: 46px;
  padding: 0 var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--surface-2);
}
.field small,
.account-links {
  color: var(--text-muted);
}
.account-links {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4);
  font-size: 14px;
}
.account-links a {
  color: var(--accent);
}
.error {
  color: var(--danger);
}
.notice {
  padding: var(--space-4);
  border: 1px solid var(--success);
  background: var(--surface-2);
}
</style>
