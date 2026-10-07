<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { accountApi, ApiError } from '@/api/client'
import BaseButton from '@/design-system/BaseButton.vue'

const props = defineProps<{ action: 'verify' | 'reset' }>()
const route = useRoute()
const router = useRouter()
const password = ref('')
const loading = ref(props.action === 'verify')
const done = ref(false)
const error = ref('')
const token = typeof route.query.token === 'string' ? route.query.token : ''

async function runVerify() {
  if (!token) {
    error.value = 'Link inválido.'
    loading.value = false
    return
  }
  try {
    await accountApi.verifyEmail(token)
    done.value = true
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.reason : 'Não foi possível confirmar.'
  } finally {
    loading.value = false
  }
}

async function reset() {
  loading.value = true
  try {
    await accountApi.resetPassword(token, password.value)
    done.value = true
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.reason : 'Não foi possível redefinir.'
  } finally {
    loading.value = false
  }
}

onMounted(() => props.action === 'verify' && runVerify())
</script>

<template>
  <main class="token-screen">
    <section class="token-card panel">
      <p class="label subtle">Conta do jogador</p>
      <h1 class="heading">{{ action === 'verify' ? 'Confirmar e-mail' : 'Redefinir senha' }}</h1>
      <p v-if="loading">Validando…</p>
      <p v-else-if="error" class="error" role="alert">{{ error }}</p>
      <template v-else-if="done">
        <p>{{ action === 'verify' ? 'E-mail confirmado.' : 'Senha alterada com sucesso.' }}</p>
        <BaseButton variant="primary" @click="router.push({ name: 'login' })">Entrar</BaseButton>
      </template>
      <form v-else class="form" @submit.prevent="reset">
        <label class="field">
          <span class="label">Nova senha</span>
          <input v-model="password" type="password" minlength="10" maxlength="128" required />
        </label>
        <BaseButton type="submit" variant="primary" :loading="loading">Salvar senha</BaseButton>
      </form>
    </section>
  </main>
</template>

<style scoped>
.token-screen {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: var(--space-4);
}
.token-card {
  width: min(440px, 100%);
  padding: var(--space-6);
  display: grid;
  gap: var(--space-4);
}
.form,
.field {
  display: grid;
  gap: var(--space-3);
}
.field input {
  min-height: 46px;
  padding: 0 var(--space-3);
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
}
.error {
  color: var(--danger);
}
</style>
