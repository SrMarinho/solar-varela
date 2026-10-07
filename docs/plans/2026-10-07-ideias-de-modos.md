# Modos de jogo: ideias detalhadas

## Contexto
O jogo tem hoje o **Clássico** e o **Sexto Sentido** (trunfos pagos com Intuição). O usuário quer conhecer outros modos possíveis: o primeiro que lhe veio à cabeça foi um **mercado dentro da partida**, mas sem saber o que vender nem como se ganha dinheiro.

Este documento detalha cada ideia (premissa, regras, vitória, por que diverte, riscos, o que o código já tem e esforço) para ele escolher o que vira plano de implementação.

**Base que já existe e ajuda qualquer modo:**
- motor de eventos determinístico, com replay;
- trunfos com 50 efeitos prontos (`domain/abilities/effects.py`), efeitos armados, sorteio e catálogo;
- bots com bloco de dedução (`application/bots/knowledge.py`);
- espectador e modo transmissão;
- cenas de ativação, palpite e refutação;
- relatório do fim da partida;
- configuração `settings.mode`;
- tela de Modos de jogo (`/modos`).

**Legenda de esforço:**
- **Baixo:** dias. Muda regras ou parâmetros e reaproveita quase tudo.
- **Médio:** 1 a 2 semanas. Precisa de um sistema novo, interface e ajuste nos bots.
- **Alto:** semanas. Regras novas de informação ou papéis secretos, com risco de vazamento na projeção.

---

## 1. Mercado Negro (economia)
**Premissa.** No porão do Solar funciona um mercado clandestino. Informação, favores e atalhos têm preço, pago em **réis**.

**Como se ganha dinheiro:**

| Fonte | Valor | Comportamento que incentiva |
|---|---|---|
| Início do seu turno | +1 | É a base |
| Mostrar carta numa refutação | +2 | Colaborar: o informante cobra |
| Entrar num cômodo novo para você | +1 | Explorar a casa |
| Cofre: o 1º a entrar no cômodo sorteado | +3 | Corrida, um cofre por partida e outro a cada 4 rodadas |
| Palpite que ninguém refutou | +2 | Prêmio de "pista quente" |
| Vender um item de volta | metade do preço | Liquidez |
| Acusação errada | perde metade (vai para o "pote") | Risco |

**O que se compra:**
- **Vitrine compartilhada:** sempre 4 itens à vista. Quem compra leva o item e outro entra no lugar, sorteado do baralho do mercado. Todos veem a vitrine e as compras, mas não o que o item revelou.
- **Trunfos como mercadoria:** os 50 trunfos atuais, com preço = custo em Intuição × 2 réis. Cada um é de uso único, e cada jogador guarda até 3.
- **Exclusivos do mercado:**
  - **Jornal da manhã (4):** revela uma pista do caso a todos (liga com o plano das pistas).
  - **Telegrama anônimo (6):** uma pista só para você.
  - **Suborno (preço livre):** oferece réis a um jogador para ele mostrar 1 carta escolhida por ele. Ele aceita ou recusa, e a mesa vê só que houve proposta.
  - **Seguro de acusação (8):** se a acusação estiver errada, você não é eliminado e perde só o seguro.
  - **Leilão da rodada:** no início de cada rodada, um item raro (ex.: "ver 1 carta do envelope") vai a lance secreto. O vencedor paga o lance; os outros não pagam nada.

**Variantes:**
- o mercado só abre no Saguão;
- os preços sobem quando muita gente compra (inflação).

**Vitória:** a mesma do Clássico, com um prêmio extra no relatório: "maior fortuna".

**Por que diverte:**
- dilemas novos: gastar agora ou guardar para o leilão, explorar ou palpitar;
- refutar passa a ter lado bom;
- o suborno cria conversa e blefe.

**Riscos:**
- quem fica rico no começo pode disparar na frente. Mitigação: teto de 15 réis e itens de informação com recarga por comprador;
- a economia precisa de balanceamento com bots, mas o simulador já existe.

**Já existe:** trunfos, efeitos, relatório, cenas, simulador de balanceamento.

**Falta:**
- componente `Wallet`;
- eventos `MoneyEarned`, `ItemBought`, `BribeOffered` e `AuctionWon`;
- um `MarketSystem`;
- tela da vitrine e cena "Compra!";
- regras de compra dos bots.

**Esforço:** Médio.

## 2. Cúmplice (dedução social)
**Premissa.** O assassino tem um cúmplice sentado à mesa.

**Regras:**
- Um jogador é sorteado em segredo como cúmplice e recebe 1 carta do envelope.
- Ele joga normalmente, mas pode mentir uma vez por partida numa refutação: diz "não tenho" quando tem, ou mostra uma carta que não combina com o palpite.
- Qualquer jogador pode **denunciar** quem acha que é o cúmplice, uma vez por partida.
  - Se acertar, o cúmplice sai e o denunciante ganha um trunfo ou uma pista.
  - Se errar, o denunciante perde a próxima vez.

**Vitória:**
- os detetives ganham ao resolver o caso;
- o cúmplice ganha se ninguém resolver até a rodada X, ou se alguém errar a acusação por causa da mentira dele.

**Por que diverte:** traz desconfiança, leitura de comportamento e conversa, e muda toda a dedução.

**Riscos:**
- a mentira quebra a premissa do bloco automático (✗ vira "talvez"). O bloco precisa marcar essas inferências como "não confiáveis";
- vazamento na projeção é crítico: espectador e log não podem revelar o papel;
- bots precisam saber mentir e suspeitar.

**Esforço:** Alto.

## 3. Segundo Crime
**Premissa.** Na rodada 5, as luzes se apagam e acontece outro crime.

**Regras:**
- Na rodada 5, uma das 3 cartas do envelope (sorteada) é trocada por outra da mesma categoria, tirada das cartas públicas ou do baralho reserva.
- A mesa sabe só a categoria que mudou: "a arma do crime agora é outra".
- Quem tinha essa carta na mão continua com ela.

**Vitória:** acusar o envelope atual.

**Por que diverte:** quem estava perto da resposta precisa se readaptar, o que pune a pressa e premia o bloco bem cuidado.

**Riscos:**
- precisa de cartas sobrando na categoria. Com 3 jogadores sobram cartas públicas; com 6, é preciso tirar uma carta do jogo no início;
- o bloco precisa "reabrir" a categoria.

**Esforço:** Médio.

## 4. Relâmpago
**Premissa.** Uma partida inteira no intervalo do café.

**Regras:**
- Turno de 30 s e refutação de 10 s.
- Sem dados: você anda até 6 casas, quantas quiser.
- Baralho reduzido: 4 suspeitos, 4 armas e 6 cômodos.
- Refutação automática sempre ligada.

**Vitória:** a do Clássico, com limite de 8 rodadas. Se acabar, ganha quem tiver o melhor palpite registrado.

**Por que diverte:** é ótimo para celular, Discord e para quem está começando.

**Riscos:** o baralho reduzido precisa de suporte no catálogo e no tabuleiro (cômodos fora de uso fechados).

**Esforço:** Baixo a médio.

## 5. Duplas
**Premissa.** Parceiros de investigação.

**Regras:**
- 2 contra 2 ou 3 contra 3.
- Os parceiros dividem o bloco e veem as mãos um do outro.
- Uma vez por rodada, podem trocar 1 carta da mão em segredo.
- A refutação a um parceiro é automática e não revela nada à mesa.

**Vitória:** a dupla de quem acusar certo.

**Por que diverte:** traz coordenação e um bom papo de equipe por voz.

**Riscos:** precisa de projeção por equipe (um tipo de audiência novo). Duas pessoas sabendo o dobro aceleram muito a partida.

**Esforço:** Médio.

## 6. Casos com História (campanha)
**Premissa.** Cada partida é um capítulo, com roteiro.

**Regras:**
- Introdução narrada, com imagem.
- Envelope fixo ou sorteado entre 3 finais possíveis.
- Pistas narrativas em rodadas fixas.
- Eventos de roteiro, como "a porta da Adega emperra na rodada 6".
- Epílogo que explica o crime.

**Vitória:** a do Clássico, mais conquistas por caso.

**Por que diverte:** dá motivo para voltar e base para pacotes pagos (DLC). Combina com as pistas.

**Riscos:** custa conteúdo (texto e arte) mais que código.

**Esforço:** Médio no código. O conteúdo é contínuo.

## 7. Cooperativo contra o Relógio
**Premissa.** Todos contra o caso antes do amanhecer.

**Regras:**
- Bloco compartilhado.
- A mão de cada um continua secreta, mas a refutação é pública.
- São N rodadas, e a acusação é feita em conjunto por votação.
- O relógio anda mais rápido a cada palpite redundante.

**Vitória:** acertar antes do amanhecer. Todos ganham ou todos perdem.

**Por que diverte:** é o melhor modo para iniciantes e para família, e ensina o jogo.

**Riscos:** com bloco compartilhado e refutação pública, o caso fica fácil. É preciso calibrar o relógio.

**Esforço:** Médio.

## 8. Assassino à Mesa (assimétrico, 1 contra todos)
**Premissa.** Um jogador É o assassino.

**Regras:**
- O assassino escolhe o envelope no início.
- A cada rodada, ele faz uma ação de despiste:
  - **plantar prova:** uma pista falsa que parece verdadeira, no máximo 2 por partida;
  - **apagar pegadas:** um palpite não pode ser refutado;
  - **mover um corpo:** troca a arma de cômodo.
- Os detetives têm as regras normais.

**Vitória:**
- o assassino ganha se ninguém acertar até a rodada X;
- os detetives ganham se alguém acertar.

**Por que diverte:** dá um vilão humano, ótimo para transmissão.

**Riscos:**
- balanceamento difícil;
- pistas falsas contradizem o bloco automático, como no Cúmplice.

**Esforço:** Alto.

## 9. Interrogatório (sem dados)
**Premissa.** O detetive não corre pela casa: ele interroga.

**Regras:**
- Não há tabuleiro de movimento.
- Na sua vez, você escolhe um jogador e faz uma pergunta de sim ou não sobre cartas, como "você tem alguma arma de fogo?" ou "você tem a Biblioteca ou a Adega?".
- O alvo responde a verdade, e a mesa inteira ouve.

**Vitória:** a do Clássico.

**Por que diverte:** é dedução pura, rápida e muito boa para celular. Parece "Cara a Cara" com cartas.

**Riscos:**
- precisa de um gerador de perguntas válidas, com atributos nas cartas (o catálogo hoje não tem);
- pode ficar rápido demais.

**Esforço:** Médio.

## 10. Blecaute / Neblina (informação oculta no tabuleiro)
**Premissa.** A energia caiu.

**Regras:**
- Você só vê peões e armas a até 6 casas de você ou no mesmo cômodo.
- O movimento dos outros é oculto, e os palpites mostram só o cômodo.
- Com o Lampião, um item, você ilumina o tabuleiro todo por uma rodada.

**Vitória:** a do Clássico.

**Por que diverte:** dá clima de suspense e muda a leitura do tabuleiro.

**Riscos:**
- a projeção por jogador precisa esconder posições, o que dá trabalho com espectador;
- o tabuleiro em PixiJS precisa de névoa.

**Esforço:** Médio a alto.

## 11. Mansão Trancada (tabuleiro que encolhe)
**Premissa.** O Barão manda trancar a casa, cômodo por cômodo.

**Regras:**
- A cada 2 rodadas, um cômodo é trancado e ninguém mais entra.
- O cômodo trancado nunca é o do envelope.
- O cômodo trancado é anunciado com uma cena.

**Vitória:** a do Clássico.

**Por que diverte:** dá pressão crescente, e cada tranca é uma meia pista que a mesa precisa interpretar.

**Riscos:**
- quem estiver dentro do cômodo é expulso para o corredor;
- tirar o envelope do sorteio de trancas entrega informação, mas isso é intencional.

**Já existe:** o efeito Porta trancada e as passagens.

**Esforço:** Baixo a médio.

## 12. Testemunhas na Casa (exploração)
**Premissa.** Criados do Solar circulam pela casa e sabem coisas.

**Regras:**
- 3 personagens que não são jogadores (mordomo, cozinheira, jardineiro) ficam em cômodos, sorteados por partida.
- Quem termina o turno no cômodo de um deles pode interrogá-lo. Ele responde "vi X saindo daqui" (revela uma carta da mão de alguém ou descarta uma carta do envelope) e depois muda de cômodo.

**Vitória:** a do Clássico.

**Por que diverte:** dá motivo para andar pela casa e mais vida ao tabuleiro, e os criados têm arte própria.

**Esforço:** Médio.

## 13. Liga / Pontos (várias partidas)
**Premissa.** Uma temporada de casos com os mesmos amigos.

**Regras:**
- Uma série de 3 a 5 partidas.
- Pontos por partida: acertar dá 10, acertar mais rápido dá bônus, cada refutação dá 1 e acusação errada tira 5.
- Placar acumulado entre as partidas.

**Por que diverte:** o "jogar de novo" vira campeonato, ótimo para transmissão e torneios.

**Já existe:** "jogar novamente", `round_start_version` e o relatório.

**Esforço:** Baixo.

## 14. Blefe (refutação com risco)
**Premissa.** Detetives também mentem.

**Regras:**
- O refutador pode dizer "não tenho" mesmo tendo a carta.
- Quem sugeriu pode **contestar**: se havia mentira, o mentiroso perde a vez e mostra a carta a todos; se não havia, quem contestou perde a vez.
- Cada um tem 2 contestações por partida.

**Vitória:** a do Clássico.

**Por que diverte:** traz tensão e leitura de pessoas.

**Riscos:** é a mesma questão do bloco "não confiável" do Cúmplice. Uma versão mais leve do Cúmplice, sem papel secreto.

**Esforço:** Médio.

---

## Combinações
Os modos podem virar **regras opcionais combináveis**, em vez de modos exclusivos. A tela de modos já suporta isso bem com toggles no lobby. Exemplos:
- Sexto Sentido + Mansão Trancada;
- Mercado Negro + Segundo Crime;
- Relâmpago + Liga.

## Recomendação de ordem
1. **Liga** e **Mansão Trancada**: baixo esforço, muita variedade.
2. **Mercado Negro**: reaproveita os trunfos e é a ideia do usuário.
3. **Relâmpago**: abre caminho para Discord e celular.
4. **Casos com História**: base de monetização, junto com as pistas.
5. **Cúmplice**, **Blefe** e **Assassino à Mesa** juntos, porque compartilham a infraestrutura de "informação não confiável".
