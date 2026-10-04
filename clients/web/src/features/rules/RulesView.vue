<script setup lang="ts">
import { useRouter } from 'vue-router'

import BaseButton from '@/design-system/BaseButton.vue'
import DecoDivider from '@/design-system/DecoDivider.vue'

const router = useRouter()

const steps = [
  {
    title: '1. Mover',
    text: 'Na sua vez, role 2 dados e ande até esse número de casas, sem diagonais e sem passar pela mesma casa duas vezes. Peões bloqueiam corredores. Em cômodos com passagem secreta (Cozinha ↔ Escritório do Barão, Observatório ↔ Adega) você pode usá-la no lugar dos dados.',
  },
  {
    title: '2. Entrar em cômodo',
    text: 'Cômodos só são acessados pelas portas douradas. Entrar encerra o movimento. Se você começou o turno num cômodo, não pode sair e voltar a ele no mesmo turno.',
  },
  {
    title: '3. Palpitar',
    text: 'Dentro de um cômodo, sugira um suspeito e uma arma — o cômodo é aquele onde você está. As peças citadas são levadas até lá. Um palpite por turno, e não no mesmo cômodo em turnos seguidos, a menos que tenha saído ou sido transportado.',
  },
  {
    title: '4. Refutar',
    text: 'A partir do jogador seguinte, o primeiro que tiver uma das cartas citadas mostra uma delas, em segredo, só para quem palpitou. Os outros só sabem que alguém mostrou. Se ninguém puder, todos ficam sabendo.',
  },
  {
    title: '5. Anotar',
    text: 'O bloco do detetive é privado. Ele marca automaticamente suas cartas, as cartas na mesa e tudo o que você descobre. Clique numa célula para alternar ✗ / ✓ / ?.',
  },
  {
    title: '6. Acusar',
    text: 'Quando tiver certeza, acuse: suspeito, arma e cômodo, em qualquer momento da sua vez. Acertou, venceu. Errou, está fora — mas continua mostrando cartas quando solicitado.',
  },
]
</script>

<template>
  <main class="rules">
    <BaseButton variant="ghost" icon="back" @click="router.push({ name: 'menu' })"
      >Voltar</BaseButton
    >
    <h1 class="display-lg">Como jogar</h1>
    <p class="muted">
      Rio de Janeiro, 1927. O Barão Varela foi encontrado morto durante a festa de gala. Seis
      convidados, seis armas, nove cômodos. Descubra quem, com o quê e onde antes dos outros.
    </p>
    <DecoDivider />
    <ol class="steps">
      <li v-for="step in steps" :key="step.title" class="step panel">
        <h2 class="subheading">{{ step.title }}</h2>
        <p class="muted">{{ step.text }}</p>
      </li>
    </ol>
    <p class="body-sm subtle">
      Tempo de turno, refutação e acusação aparecem num anel; se acabar, a vez passa
      automaticamente.
    </p>
  </main>
</template>

<style scoped>
.rules {
  max-width: 820px;
  margin: 0 auto;
  padding: var(--space-5) var(--space-4) var(--space-7);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.rules > :first-child {
  align-self: flex-start;
}
.steps {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--space-4);
}
.step {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-5);
}
.step h2 {
  font-family: var(--font-display);
  color: var(--accent);
}
</style>
