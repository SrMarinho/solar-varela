/** The classic rules, step by step (the rules overlay and the modes screen). */
export const CLASSIC_STEPS = [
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
