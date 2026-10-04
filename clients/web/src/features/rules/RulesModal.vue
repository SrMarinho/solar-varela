<script setup lang="ts">
import AppModal from '@/design-system/AppModal.vue'
import DecoDivider from '@/design-system/DecoDivider.vue'

/** The rules as an overlay over the main menu. */
const open = defineModel<boolean>('open', { required: true })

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
  <AppModal v-model:open="open" title="Como jogar" width="860px">
    <div class="rules">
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
      <section class="mode panel">
        <h2 class="subheading">Modo Habilidades</h2>
        <p class="muted">
          Opcional, escolhido pelo anfitrião no lobby. No início, cada detetive recebe três
          habilidades sorteadas e fica com uma. Elas custam <b>Intuição</b>, que começa em 1 e
          cresce 1 a cada turno seu (máximo 6), e precisam de alguns turnos para recarregar. Só
          podem ser usadas na sua vez. Toda vez que alguém erra uma acusação, quem ainda está no
          caso sorteia mais uma habilidade (até três). Todos veem quando você usa uma habilidade; o
          que ela revela, só você.
        </p>
      </section>
      <p class="body-sm subtle">
        Tempo de turno, refutação e acusação aparecem num anel; se acabar, a vez passa
        automaticamente.
      </p>
    </div>
  </AppModal>
</template>

<style scoped>
.rules {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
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
  padding: var(--space-4);
}
.mode {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
}
.mode h2,
.step h2 {
  font-family: var(--font-display);
  color: var(--accent);
}
</style>
