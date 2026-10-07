# O Caso do Solar Varela — Documento de Design do Jogo

> Jogo de dedução digital para 3–6 jogadores. Este documento descreve **o que o jogo é**, **as regras de negócio** (o motor), **a interface** (o que o jogador vê e faz) e **o elo entre os dois** (como cada estado do motor se traduz em tela, e como cada ação de tela vira um comando validado).

---

## Sumário

1. [Visão geral](#1-visão-geral)
2. [Glossário](#2-glossário)
3. [Regras de negócio](#3-regras-de-negócio)
4. [Máquinas de estado](#4-máquinas-de-estado)
5. [Comandos, eventos e visibilidade](#5-comandos-eventos-e-visibilidade)
6. [Interface (UI)](#6-interface-ui)
7. [O elo entre regras e UI](#7-o-elo-entre-regras-e-ui)
8. [Casos de borda](#8-casos-de-borda)
9. [Arquitetura de referência](#9-arquitetura-de-referência)
10. [Apêndice: constantes e configuração](#10-apêndice-constantes-e-configuração)

---

## 1. Visão geral

### 1.1 Premissa
Teresina, Piauí, 1927. Uma noite de chuva forte. No Solar Varela, residência Art Déco do Barão Varela, uma festa de gala termina com o anfitrião encontrado morto. Seis convidados estavam na casa. Um deles é o culpado.

### 1.2 Objetivo
Ser o primeiro jogador a **acusar corretamente** as três peças do crime, guardadas no envelope lacrado:
- **Quem** (suspeito)
- **Com o quê** (arma)
- **Onde** (cômodo)

### 1.3 Ciclo do jogo em uma frase
O jogador se move pelo solar, entra em cômodos, formula **palpites** que os outros jogadores tentam **refutar** mostrando cartas em segredo, anota o que descobre no **bloco do detetive** e, quando tem certeza, faz uma **acusação** única e definitiva.

### 1.4 Pilares de experiência
| Pilar | O que significa no produto |
|---|---|
| Dedução justa | Toda informação necessária para vencer é obtível dentro das regras. Nada depende de sorte na reta final. |
| Segredo controlado | Cada jogador vê exatamente o que tem direito de ver. A UI nunca vaza informação privada. |
| Tensão elegante | Ritmo de turno curto, momentos de revelação com peso, silêncio visual no resto do tempo. |
| Clareza | Em qualquer instante o jogador sabe: de quem é a vez, o que pode fazer e o que está esperando. |

---

## 2. Glossário

| Termo | Definição |
|---|---|
| **Partida** | Uma sessão de jogo do lobby até o resultado. |
| **Jogador** | Pessoa (ou bot) participante. Controla um suspeito. |
| **Suspeito** | Um dos 6 personagens. Também é uma carta e um peão. |
| **Arma** | Um dos 6 objetos. É uma carta e um marcador no tabuleiro. |
| **Cômodo** | Um dos 9 ambientes onde palpites podem ser feitos. É uma carta. |
| **Saguão** | Área central. Guarda o envelope. Não é cômodo de palpite, mas é onde acusações são feitas (ver 3.9). |
| **Envelope** | Contém 1 suspeito, 1 arma e 1 cômodo: a solução. |
| **Mão** | Cartas privadas de um jogador. |
| **Cartas públicas** | Cartas que sobraram na distribuição e ficam visíveis para todos. |
| **Casa** | Unidade de movimento nos corredores. |
| **Porta** | Casa de corredor adjacente a um cômodo que permite entrar nele. |
| **Passagem secreta** | Ligação direta entre dois cômodos. |
| **Palpite** | Hipótese (suspeito + arma + cômodo atual) submetida à refutação. |
| **Refutação** | Ato de mostrar em segredo uma carta que contradiz o palpite. |
| **Acusação** | Afirmação final sobre o conteúdo do envelope. Errou, está eliminado. |
| **Eliminado** | Jogador que acusou errado. Não age mais, mas continua refutando. |
| **Bloco do detetive** | Anotações privadas do jogador. |
| **Projeção** | Visão do estado da partida filtrada para um jogador específico. |

---

## 3. Regras de negócio

### 3.1 Componentes do jogo

#### Suspeitos (6)
| ID | Nome | Cor | Ícone | Casa inicial |
|---|---|---|---|---|
| `celeste` | Condessa Celeste Varela | `#C2415A` | coroa | S1 |
| `otavio` | Coronel Otávio Brandão | `#E0B04A` | medalha | S2 |
| `henrique` | Dr. Henrique Salles | `#3E8FB0` | estetoscópio | S3 |
| `odette` | Madame Odette Lumière | `#9A6BC4` | pluma | S4 |
| `iris` | Srta. Íris Monteiro | `#4FB286` | caneta-tinteiro | S5 |
| `bento` | Sr. Bento Arruda | `#9AA0A8` | sino de serviço | S6 |

As casas iniciais (S1–S6) ficam na borda do tabuleiro, distribuídas de forma que nenhuma tenha vantagem significativa em distância média para os cômodos.

#### Armas (6)
| ID | Nome |
|---|---|
| `abridor` | Abridor de cartas de prata |
| `arsenico` | Frasco de arsênico |
| `revolver` | Revólver de bolso |
| `cordao` | Cordão de cortina |
| `estatueta` | Estatueta de bronze |
| `bengala` | Bengala com castão de marfim |

#### Cômodos (9)
| ID | Nome | Posição | Portas | Passagem secreta para |
|---|---|---|---|---|
| `cozinha` | Cozinha | Canto NO | 1: sul | `escritorio` |
| `salao` | Salão de Baile | Topo, centro | 4: 2 ao sul, oeste, leste | — |
| `observatorio` | Observatório | Canto NE | 1: sul | `adega` |
| `estufa` | Estufa Tropical | Lateral oeste | 2: norte, leste | — |
| `musica` | Sala de Música | Lateral leste (alto) | 2: oeste, sul | — |
| `biblioteca` | Biblioteca | Lateral leste (baixo) | 2: norte, oeste | — |
| `adega` | Adega | Canto SO | 1: norte | `observatorio` |
| `galeria` | Galeria de Retratos | Base, centro | 3: 2 ao norte, leste | — |
| `escritorio` | Escritório do Barão | Canto SE | 1: norte | `cozinha` |

O Saguão ocupa o centro: é feito de casas de corredor (não é cômodo, não aceita palpite) e
só se entra nele pelas aberturas norte e sul. As passagens ligam cômodos em cantos opostos
do tabuleiro e são bidirecionais. Cada porta fica onde a arte do cômodo tem uma abertura na parede.

#### Totais
- 6 + 6 + 9 = **21 cartas**.
- 3 vão para o envelope, **18 são distribuídas**.

### 3.2 Configuração da partida

**Pré-condições:** 3 a 6 jogadores no lobby, todos marcados como prontos, cada um com um suspeito distinto.

**Passos (executados pelo servidor, de forma atômica):**
1. Sortear 1 suspeito, 1 arma e 1 cômodo para o envelope (sorteio uniforme e independente por categoria).
2. Embaralhar as 18 cartas restantes.
3. Calcular `porJogador = floor(18 / n)` e `sobra = 18 mod n`.
4. Distribuir `porJogador` cartas a cada jogador.
5. As `sobra` cartas viram **cartas públicas**, visíveis a todos.
6. Posicionar cada peão de suspeito controlado em sua casa inicial. Suspeitos não controlados também são posicionados (podem ser convocados por palpites).
7. Posicionar cada arma em um cômodo aleatório distinto.
8. Sortear o primeiro jogador. A ordem segue a ordem dos assentos no lobby, a partir dele.
9. Pré-preencher o bloco do detetive de cada jogador com as cartas da própria mão e as cartas públicas.

| Jogadores | Cartas por jogador | Cartas públicas |
|---|---|---|
| 3 | 6 | 0 |
| 4 | 4 | 2 |
| 5 | 3 | 3 |
| 6 | 3 | 0 |

### 3.3 Estrutura do turno

Um turno pertence ao **jogador ativo** e segue esta ordem:

1. **Início de turno.** Se o jogador está eliminado, o turno é pulado automaticamente.
2. **Movimento** (escolher **uma** opção):
   - a) Rolar os dados e andar.
   - b) Usar a passagem secreta do cômodo atual (se houver).
   - c) Permanecer no cômodo atual **somente** se foi transportado para ele por palpite de outro jogador desde o seu último turno.
3. **Palpite** (opcional): somente se terminou o movimento dentro de um cômodo.
4. **Acusação** (opcional): pode ser feita em qualquer momento do próprio turno, inclusive sem ter se movido.
5. **Fim de turno:** manual (botão "Encerrar vez") ou automático quando não resta ação possível.

### 3.4 Movimento

- **Dados:** 2d6. O resultado é a quantidade **máxima** de casas; o jogador pode parar antes apenas ao entrar em um cômodo.
- **Direção:** ortogonal (sem diagonais).
- **Bloqueios:** não pode entrar em casa ocupada por outro peão. Cômodos não têm limite de ocupação.
- **Sem repetição:** não pode passar pela mesma casa duas vezes no mesmo movimento.
- **Entrar em cômodo:** apenas pela porta. Entrar encerra o movimento, independentemente dos pontos restantes.
- **Sair de cômodo:** por qualquer porta dele; a primeira casa fora já conta 1 ponto.
- **Saguão:** é atravessável como corredor, mas não é cômodo de palpite.
- **Proibição de retorno:** quem começou o turno em um cômodo não pode sair e entrar no mesmo cômodo no mesmo turno.
- **Passagem secreta:** substitui a rolagem. O jogador vai direto ao cômodo ligado e o movimento termina.
- **Sem movimento possível:** se nenhuma casa é alcançável (todas bloqueadas), o jogador pode apenas acusar ou encerrar a vez.

**Cálculo de casas alcançáveis:** feito pelo motor com BFS limitado ao valor dos dados, respeitando bloqueios. A UI apenas renderiza o resultado.

### 3.5 Palpite

- Só pode ser feito com o peão **dentro de um cômodo**.
- O cômodo do palpite é **obrigatoriamente** o cômodo atual (não é escolha).
- O jogador escolhe 1 suspeito e 1 arma livremente (incluindo cartas da própria mão, como blefe).
- **Um palpite por turno.**
- **Restrição de repetição:** não pode palpitar no mesmo cômodo em turnos consecutivos, a menos que tenha saído e voltado, ou tenha sido transportado para ele por outro jogador.
- **Efeitos no tabuleiro:**
  - O peão do suspeito citado é transportado para o cômodo (se ainda não estiver nele).
  - A arma citada é transportada para o cômodo.
  - Se o suspeito transportado pertence a um jogador, esse jogador ganha o direito "transportado" (ver 3.4, opção c).

### 3.6 Refutação

- Começa no jogador seguinte ao que palpitou, em sentido horário (ordem dos assentos).
- O primeiro jogador que tiver **ao menos uma** das três cartas é o **refutador**:
  - Com uma carta correspondente: deve mostrá-la.
  - Com duas ou três: escolhe **qual** mostrar.
- A carta é revelada **somente** ao jogador que palpitou.
- Os demais sabem apenas **quem** refutou, não **qual** carta.
- A refutação para no primeiro refutador. Os jogadores seguintes não são consultados.
- Se ninguém tiver nenhuma carta, o palpite é **não refutado**, e isso é público.
- **Jogadores eliminados continuam refutando** normalmente.
- Cartas públicas não participam da refutação (todos já as conhecem).
- O jogador que palpitou **nunca** refuta o próprio palpite.

> **Regra de integridade:** o refutador não pode recusar mostrar uma carta que possui. O motor calcula quais cartas da mão dele correspondem e só permite escolher entre elas.

### 3.7 Acusação

- Feita pelo jogador ativo, em qualquer fase do seu turno exceto durante uma refutação pendente.
- Exige suspeito, arma e cômodo. **Não** exige estar em um cômodo específico.
- Requer confirmação explícita (duas etapas).
- **Correta:** o jogador vence. A partida termina e o envelope é revelado a todos.
- **Incorreta:**
  - O envelope é revelado **somente** ao acusador.
  - O jogador é **eliminado**: perde todos os turnos futuros.
  - Seu peão permanece no tabuleiro (pode ser convocado por palpites, não bloqueia corredores; é movido para o cômodo mais próximo se estiver em corredor).
  - Continua refutando.
  - Os demais sabem que a acusação errou e veem qual foi a combinação acusada (configurável; padrão: pública).

### 3.8 Fim de partida

| Condição | Resultado |
|---|---|
| Acusação correta | Vitória do acusador. |
| Todos os jogadores eliminados | Sem vencedor. Envelope revelado a todos. |
| Resta um único jogador ativo | Ele continua jogando até acusar (padrão), ou vence automaticamente (opção de sala `lastStandingWins`). |
| Todos os humanos saíram | Partida abandonada. |

**Relatório da partida:** ao fim, todos podem abrir o relatório (resumo, destaques, números por
jogador, mãos reveladas, como o envelope foi descoberto e linha do tempo). No modo Sexto Sentido ele
ganha: trunfos usados e Intuição gasta, o mais usado, quantos foram barrados e as segundas
chances; por jogador, os trunfos que teve (quantas vezes usou cada um, os não usados em cinza),
pistas obtidas por trunfo, quantas vezes foi alvo e quantas barrou; destaques Estrategista,
Alvo preferido e Escudo; e cada ativação, bloqueio e segunda chance na linha do tempo.

### 3.9 Tempo e inatividade

| Situação | Tempo padrão | Ação automática ao expirar |
|---|---|---|
| Turno (total) | 90 s | Encerra a vez. Nenhum palpite ou acusação é feito automaticamente. |
| Escolha de carta na refutação | 30 s | Mostra uma carta válida aleatória. |
| Confirmar acusação | 20 s | Cancela a acusação. |
| Lobby sem início | 15 min | Sala fechada. |

- **Inatividade:** 3 timeouts consecutivos de turno marcam o jogador como **ausente**; seus turnos passam a ser pulados imediatamente. Ele volta a ativo ao realizar qualquer ação.
- **Desconexão:** o jogador tem 120 s para reconectar. Durante esse período, seus turnos usam o timeout normal. Refutações pendentes dele usam o timeout de refutação. Após 120 s sem reconexão, um bot assume (opção de sala) ou ele segue como ausente.

### 3.10 Bloco do detetive (regras)

- Privado. Nunca é transmitido a outros jogadores.
- Grade: 21 linhas (cartas) × colunas (um por jogador + "Envelope").
- Estados de célula: `vazio`, `nao_tem` (✗), `tem` (✓), `talvez` (?), e nota de texto livre por linha.
- **Auto-marcação** (pode ser desligada pelo jogador):
  - Cartas da própria mão: ✓ na própria coluna e ✗ em todas as outras.
  - Cartas públicas: ✗ em todas as colunas e no envelope.
  - Carta recebida em refutação: ✓ na coluna do refutador, ✗ nas demais.
  - Jogadores que foram consultados e não refutaram: ✗ nas três cartas do palpite, nas suas colunas.
  - Palpite não refutado: ✗ para todos os jogadores consultados nas três cartas (as que não estão na mão do próprio jogador são candidatas fortes ao envelope).
- **Auto-dedução** (avançado, desligado por padrão): resolver restrições simples, como "se só falta um suspeito, marcar envelope".
- O bloco nunca bloqueia ações. É ferramenta, não regra.

### 3.11 Invariantes do motor

O motor deve garantir em qualquer estado válido:
1. Toda carta está em exatamente um lugar: envelope, mão de um jogador, ou públicas.
2. O envelope contém exatamente 1 suspeito, 1 arma e 1 cômodo.
3. No máximo um peão por casa de corredor.
4. Exatamente um jogador ativo por turno quando a partida está em andamento.
5. Jogador eliminado nunca é o jogador ativo.
6. No máximo um palpite e uma acusação por turno.
7. Uma refutação pendente bloqueia todas as outras ações da partida.
8. Nenhum evento enviado a um jogador contém informação privada de outro.

### 3.12 Modo Sexto Sentido (opcional)

O anfitrião escolhe no lobby entre **Clássico** (as regras acima, intactas) e **Sexto Sentido**
(id interno `habilidades`). No Sexto Sentido, valem todas as regras clássicas, mais os
**trunfos**: cartas com efeitos especiais pagas com Intuição (no código e nos eventos, `ability`).

O menu principal tem a tela **Modos de jogo** (`/modos`): cada modo com o que o distingue e como
se joga; no Sexto Sentido também todos os trunfos, filtráveis por categoria. No
lobby, com o Sexto Sentido escolhido, "Como jogar" e "Ver os trunfos" abrem o mesmo guia.


- **Intuição:** recurso com que se pagam os trunfos. Começa em 1, ganha +1 no início de cada
  turno do jogador e tem máximo 6. É pública, como o tamanho da mão.
- **Escolha inicial:** no começo da partida, cada detetive recebe 3 trunfos sorteados e fica
  com 1. Os outros voltam ao baralho. Não há fase de espera: pode-se escolher a qualquer
  momento, e quem encerra um turno sem ter escolhido recebe um dos três sorteado.
- **Trunfos de economia** (Café forte, Meditação, Inspiração, Concentração) só geram ou
  guardam Intuição, então sozinhos não servem para nada. Por isso nunca entram na escolha
  inicial e só são sorteados (Herança do Barão, Troca, acusação errada) para quem ainda tem
  outro trunfo utilizável onde gastar.
- **Uso:** só na própria vez, fora de refutação e de acusação. Cada trunfo tem custo em
  Intuição e recarga (em turnos do próprio jogador); alguns valem uma vez por partida.
  Trunfos de reação são **armados** na sua vez e disparam depois (ex.: Imunidade,
  Segunda chance), então não há janelas de reação nem timers novos.
- **Acusação errada:** além das regras clássicas, cada jogador ainda no caso sorteia mais um
  trunfo, sem escolha, entre os que ninguém tem. Máximo de 3 trunfos por jogador.
- **Privacidade:** quais trunfos cada um tem é privado (os outros veem só a quantidade).
  Usar um trunfo é público (quem, qual e em quem); o que ele revela chega só a quem usou.
  Toda ativação vira uma cena para a mesa inteira (jogadores e espectadores): a carta entra
  girando, um brilho na cor do trunfo explode atrás dela, a tela treme e uma faixa anuncia "Ativação!" com quem usou, qual e em quem.
  Entra na fila de animações, fecha sozinha (~3 s) e Esc ou clique pulam.
- **Segunda chance:** se armada, uma acusação errada não elimina, não revela o envelope e não
  dispara o sorteio extra; o jogador só fica sabendo que errou e pode acusar de novo depois.
- **Autoridade:** o servidor valida custo, recarga, usos, vez e alvo de todo trunfo; toda
  aleatoriedade fica registrada nos eventos (replay exato), como no resto do motor.

O catálogo dos 50 trunfos (custo, recarga, alvo, efeito) fica em
`backend/src/solar_varela/domain/abilities/catalog.py`; o que cada um faz, em `effects.py`
(os ganchos de palpite e refutação ficam em `refutation.py`). Todos os 50 estão jogáveis.

Regras que valem para eles:

- Ninguém termina o movimento numa casa ocupada, nem com Passos leves (só atravessa).
- Chave mestra, Carona e Atalho secreto levam o peão direto ao cômodo e encerram o movimento;
  a Chave mestra também impede o palpite no turno.
- Porta trancada impede só a entrada andando (passagem secreta e convocação continuam valendo),
  e não vale para quem trancou.
- Olhar atento e Grampo valem até o seu próximo turno; Contraprova e Leitura labial esperam o
  seu próximo palpite. O que revelam chega só a quem usou.
- Palpite à distância usa o palpite do turno (no lugar de andar ou depois de andar), não move
  peças nem tranca o cômodo para o turno seguinte.
- Cortina de fumaça: a mesa só vê que houve um palpite; nenhuma peça se move e quem passa
  não revela nada (o bloco de notas não deduz nada desse palpite).
- Álibi: o jogador passa sem que a mesa saiba se podia refutar (diferente de "não pôde").
- Escolha forçada vale se o refutador tiver a carta escolhida; senão, a refutação segue normal.
- Interrogatório em grupo: o primeiro refutador mostra como sempre; os demais que podiam
  refutar mostram uma carta sorteada, só para quem palpitou.
- Disfarce anula trunfos de investigação contra o dono até o próximo turno dele;
  Contraespionagem anula o próximo trunfo de qualquer tipo. O custo é pago mesmo assim.
- Atraso e Bloqueio valem durante o próximo turno do alvo.
- Herança do Barão e Troca sorteiam da mesma reserva das acusações erradas (máximo de 3).

Balanceamento (outubro de 2026). O método e os relatórios ficam em `docs/balance/`.
Foram 24 mil partidas simuladas só com bots Normais, de 3 a 6 jogadores, em três rodadas de
teste A/B pareado (cada trunfo nas mesmas 200 seeds):

- **Ritmo:** o Sexto Sentido termina em ~23 turnos, contra ~25 no clássico.
- **Rodada 1 (custos originais):** Interrogatório e Contraprova davam +11 pp de vitória, Lupa
  +9 e Boato +8. Inspiração e Troca não serviam como único trunfo da mão.
- **Ajustes da rodada 2:**
  - Lupa, Interrogatório e Testemunho anônimo passaram de 3 para 4; Boato, de 4 para 5;
    Contraprova, de 2 para 3;
  - Inspiração passou a dar também +1 de Intuição e não depende mais de recarga pendente;
  - Troca pode trocar a si mesma.
- **Ajustes da rodada 3:**
  - Retrato falado e Diário do Barão passaram de 5 para 6;
  - Inspiração, Atraso e Testemunha-chave passaram a custar 1.
- **Resultado:** nenhum trunfo fica confirmado fora de ±5 pp. Testemunha-chave continua
  abaixo mesmo custando 1; o problema parece ser o desenho (limitar a refutação a um jogador
  rende pouca informação), não o custo.
- **Sem tática de bot:** Fofoca, Convocação, Porta trancada, Trancar passagens e Plantar
  evidência; por isso não dá para avaliá-las. Cronometrista e Segunda chance também não, pela
  natureza das simulações.

---

## 4. Máquinas de estado

### 4.1 Partida

```mermaid
stateDiagram-v2
    [*] --> Lobby
    Lobby --> Preparando: todos prontos + host inicia (3–6)
    Lobby --> Encerrada: timeout / host fecha
    Preparando --> EmAndamento: setup concluído
    EmAndamento --> Finalizada: acusação correta / todos eliminados
    EmAndamento --> Pausada: host pausa / todos desconectados
    Pausada --> EmAndamento: retomar
    Pausada --> Abandonada: timeout de pausa
    EmAndamento --> Abandonada: todos os humanos saem
    Finalizada --> Lobby: revanche
    Finalizada --> [*]
    Abandonada --> [*]
    Encerrada --> [*]
```

| Estado | Descrição | Ações permitidas |
|---|---|---|
| `Lobby` | Sala aberta. | Entrar, sair, escolher suspeito, marcar pronto, configurar (host), iniciar (host). |
| `Preparando` | Sorteio e distribuição. Instantâneo no servidor; a UI usa para animar. | Nenhuma. |
| `EmAndamento` | Jogo ativo. Contém a máquina de turno. | Conforme o turno. |
| `Pausada` | Relógios congelados. | Retomar (host), sair. |
| `Finalizada` | Resultado definido. | Ver resumo, revanche, sair. |
| `Abandonada` / `Encerrada` | Terminal. | Sair. |

### 4.2 Turno

```mermaid
stateDiagram-v2
    [*] --> InicioTurno
    InicioTurno --> TurnoPulado: jogador eliminado/ausente
    TurnoPulado --> [*]
    InicioTurno --> EscolhendoMovimento

    EscolhendoMovimento --> Movendo: rolar dados
    EscolhendoMovimento --> NoComodo: passagem secreta
    EscolhendoMovimento --> NoComodo: permanecer (transportado)
    EscolhendoMovimento --> Acusando: acusar

    Movendo --> NoComodo: entrou em cômodo
    Movendo --> NoCorredor: parou no corredor

    NoComodo --> MontandoPalpite: palpitar (se permitido)
    NoComodo --> Acusando: acusar
    NoComodo --> FimTurno: encerrar vez

    MontandoPalpite --> AguardandoRefutacao: confirmar palpite
    MontandoPalpite --> NoComodo: cancelar

    AguardandoRefutacao --> PosPalpite: refutado / não refutado

    PosPalpite --> Acusando: acusar
    PosPalpite --> FimTurno: encerrar vez

    NoCorredor --> Acusando: acusar
    NoCorredor --> FimTurno: encerrar vez

    Acusando --> ConfirmandoAcusacao: selecionar 3 cartas
    ConfirmandoAcusacao --> Acusando: voltar
    ConfirmandoAcusacao --> Vitoria: correta
    ConfirmandoAcusacao --> Eliminado: incorreta
    Acusando --> EstadoAnterior: cancelar

    Eliminado --> FimTurno
    Vitoria --> [*]
    FimTurno --> [*]
```

> `EstadoAnterior` significa voltar ao estado de onde a acusação foi aberta (`EscolhendoMovimento`, `NoComodo`, `NoCorredor` ou `PosPalpite`). Na implementação, guarde `returnTo` no estado de acusação.

| Estado | Quem age | Timer | O que o motor calcula |
|---|---|---|---|
| `InicioTurno` | Motor | — | Se o jogador pode jogar; flags `podeUsarPassagem`, `podePermanecer`. |
| `EscolhendoMovimento` | Ativo | Turno | Opções de movimento disponíveis. |
| `Movendo` | Ativo | Turno | Valor dos dados, casas alcançáveis, caminho. |
| `NoComodo` | Ativo | Turno | `podePalpitar` (regra de repetição e "um por turno"). |
| `NoCorredor` | Ativo | Turno | — |
| `MontandoPalpite` | Ativo | Turno | Cômodo travado; listas de suspeitos e armas. |
| `AguardandoRefutacao` | Refutador | Refutação | Ordem de consulta, refutador, cartas válidas dele. |
| `PosPalpite` | Ativo | Turno | — |
| `Acusando` / `ConfirmandoAcusacao` | Ativo | Acusação | — |
| `Eliminado` / `Vitoria` | Motor | — | Revelação e efeitos. |
| `FimTurno` | Motor | — | Próximo jogador não eliminado. |

### 4.3 Refutação (sub-máquina)

```mermaid
stateDiagram-v2
    [*] --> Consultando
    Consultando --> Consultando: jogador i não tem carta → próximo
    Consultando --> NaoRefutado: voltou ao palpitador
    Consultando --> AutoRefutacao: refutador tem exatamente 1 carta
    Consultando --> EscolhendoCarta: refutador tem 2 ou 3 cartas
    EscolhendoCarta --> CartaMostrada: escolheu / timeout (aleatória)
    AutoRefutacao --> CartaMostrada
    CartaMostrada --> [*]
    NaoRefutado --> [*]
```

Observação de UX: mesmo com uma única carta possível, o refutador pode receber uma confirmação de 1 toque ("Mostrar *Revólver de bolso*") para manter a sensação de agência. A opção de sala `autoRefuteSingle` decide se isso é automático.

### 4.4 Jogador

Duas dimensões independentes:

**Situação no jogo**
```mermaid
stateDiagram-v2
    [*] --> Ativo
    Ativo --> Eliminado: acusação incorreta
    Ativo --> Vencedor: acusação correta
    Ativo --> Ausente: 3 timeouts
    Ausente --> Ativo: qualquer ação
    Eliminado --> [*]
    Vencedor --> [*]
```

**Conexão**
```mermaid
stateDiagram-v2
    [*] --> Conectado
    Conectado --> Reconectando: socket caiu
    Reconectando --> Conectado: reconectou < 120 s
    Reconectando --> Desconectado: > 120 s
    Desconectado --> Conectado: voltou
    Desconectado --> SubstituidoPorBot: opção de sala
```

### 4.5 Carta

| Estado | Visível para |
|---|---|
| `no_envelope` | Ninguém (até revelação). |
| `na_mao(jogador)` | Dono. |
| `publica` | Todos. |
| `revelada_para(jogador)` | Dono + quem recebeu na refutação (registro histórico, a carta continua na mão). |

---

## 5. Comandos, eventos e visibilidade

### 5.1 Comandos (cliente → servidor)

Todo comando carrega `matchId`, `playerId`, `clientSeq` (idempotência) e `expectedVersion` (controle de concorrência).

| Comando | Payload | Válido quando | Erros possíveis |
|---|---|---|---|
| `JoinLobby` | `name` | Partida em `Lobby`, < 6 jogadores | `LOBBY_FULL`, `MATCH_STARTED` |
| `PickSuspect` | `suspectId` | `Lobby`, suspeito livre | `SUSPECT_TAKEN` |
| `SetReady` | `ready` | `Lobby`, suspeito escolhido | `NO_SUSPECT` |
| `UpdateSettings` | `settings` | `Lobby`, é host | `NOT_HOST` |
| `StartMatch` | — | `Lobby`, host, 3–6 prontos | `NOT_ENOUGH_PLAYERS`, `NOT_ALL_READY` |
| `RollDice` | — | `EscolhendoMovimento`, é a vez | `NOT_YOUR_TURN`, `INVALID_PHASE` |
| `MoveTo` | `path[]` | `Movendo`, caminho válido | `INVALID_PATH`, `BLOCKED`, `TOO_FAR` |
| `UseSecretPassage` | — | `EscolhendoMovimento`, em cômodo com passagem | `NO_PASSAGE` |
| `StayInRoom` | — | `EscolhendoMovimento`, flag `transportado` | `NOT_ALLOWED` |
| `MakeSuggestion` | `suspectId`, `weaponId` | `NoComodo`, `podePalpitar` | `NOT_IN_ROOM`, `ALREADY_SUGGESTED`, `REPEAT_ROOM` |
| `ShowCard` | `cardId` | `EscolhendoCarta`, é o refutador, carta válida | `NOT_REFUTER`, `INVALID_CARD` |
| `OpenAccusation` | — | Turno do jogador, sem refutação pendente | `REFUTATION_PENDING` |
| `ConfirmAccusation` | `suspectId`, `weaponId`, `roomId` | `ConfirmandoAcusacao` | `INCOMPLETE` |
| `CancelAccusation` | — | `Acusando` ou `ConfirmandoAcusacao` | — |
| `EndTurn` | — | Turno do jogador, sem refutação pendente | `REFUTATION_PENDING` |
| `UpdateNotebook` | `cardId`, `column`, `mark`/`note` | Sempre (local; sincronizado só com o próprio jogador) | — |

> O cálculo de caminho é feito no cliente para preview, mas o servidor revalida o `path` inteiro.

### 5.2 Eventos (servidor → clientes)

Cada evento tem `version` (incremental), `timestamp` e um **escopo de visibilidade**.

| Evento | Payload público | Payload privado (destinatário) |
|---|---|---|
| `PlayerJoined` / `PlayerLeft` | jogador | — |
| `SuspectPicked` | jogador, suspeito | — |
| `MatchStarted` | ordem dos turnos, primeiro jogador, cartas públicas, posições | **cada jogador:** sua mão |
| `TurnStarted` | jogador, timer | **ativo:** opções disponíveis |
| `TurnSkipped` | jogador, motivo | — |
| `DiceRolled` | jogador, valores | **ativo:** casas alcançáveis |
| `PawnMoved` | peão, caminho, destino | — |
| `SecretPassageUsed` | jogador, origem, destino | — |
| `SuggestionMade` | jogador, suspeito, arma, cômodo | — |
| `PawnSummoned` / `WeaponMoved` | peça, origem, destino | — |
| `RefutationRequested` | refutador (sem cartas) | **refutador:** cartas válidas |
| `PlayerCouldNotRefute` | jogador consultado | — |
| `CardShown` | refutador, palpitador | **palpitador:** a carta |
| `SuggestionUnrefuted` | palpitador | — |
| `AccusationMade` | jogador, combinação (se configurado) | — |
| `AccusationFailed` | jogador | **acusador:** conteúdo do envelope |
| `PlayerEliminated` | jogador | — |
| `MatchWon` | vencedor, envelope | — |
| `MatchEndedNoWinner` | envelope | — |
| `PlayerConnectionChanged` | jogador, estado | — |
| `TimerTick` (opcional) | segundos restantes | — |

### 5.3 Matriz de visibilidade

| Informação | Próprio jogador | Palpitador | Outros | Espectador |
|---|---|---|---|---|
| Própria mão | ✓ | — | ✗ | ✗ (modo transmissão ou mesa só de bots: só no fim da partida) |
| Cartas públicas | ✓ | ✓ | ✓ | ✓ |
| Conteúdo do envelope | só ao fim ou ao errar acusação | — | — | ao fim |
| Que alguém refutou | ✓ | ✓ | ✓ | ✓ |
| Qual carta foi mostrada | se foi quem mostrou | ✓ | ✗ | ✗ (modo transmissão ou mesa só de bots: só que houve, sem a carta) |
| Quantas cartas o refutador tinha | ✗ | ✗ | ✗ | ✗ |
| Bloco do detetive | ✓ | ✗ | ✗ | ✗ |
| Posições, armas, log público | ✓ | ✓ | ✓ | ✓ |

> **Modo transmissão** (`broadcast`, desligado por padrão): o anfitrião abre aos espectadores os trunfos e os eventos privados mesmo com pessoas na mesa — para transmitir ou assistir partidas de agentes. O espectador **nunca recebe a resposta** enquanto a partida corre: o envelope fica fechado e as mãos ficam escondidas (com elas o envelope era fácil de adivinhar; o painel mostra só quantas cartas cada um tem); eventos privados que citem uma carta chegam só como "carta oculta", e os que sondam o próprio envelope (Teoria, envelope revelado a quem errou a acusação) não chegam. Tudo se abre no fim. A mesa só de bots segue a mesma regra. Quem está sentado continua vendo só a própria projeção; o risco aceito é alguém sentado espiar entrando também como espectador.

> **Regra de segurança:** o servidor monta uma **projeção** por jogador. O cliente nunca recebe o estado completo para "esconder no front".

---

## 6. Interface (UI)

### 6.1 Mapa de telas

```mermaid
flowchart LR
    Menu --> Lobby
    Menu --> Tutorial
    Tutorial --> Lobby
    Menu --> Regras
    Menu --> Configuracoes
    Lobby --> Preparacao
    Preparacao --> Partida
    Partida --> Palpite
    Palpite --> Refutacao
    Refutacao --> Partida
    Partida --> Acusacao
    Acusacao --> Resultado
    Acusacao --> Partida
    Resultado --> Lobby
    Resultado --> Menu
```

### 6.2 Telas

#### Menu principal
- **Conteúdo:** logotipo, fundo com chuva em desfoque, botões "Criar sala", "Aprender jogando", "Entrar com código", "Como jogar", "Configurações".
- **Estados:** `default`, `carregando` (ao criar sala), `erro_conexao`.

#### Lobby
- **Conteúdo:** código da sala (copiável), lista de assentos (até 6), grade de seleção de suspeitos com retrato, nome, ícone e cor; configurações da sala (host); botão "Pronto"; botão "Iniciar" (host).
- **Estados por assento:** `vazio`, `ocupado`, `pronto`, `host`, `desconectado`.
- **Estados por suspeito:** `disponivel`, `selecionado_por_mim`, `ocupado_por_outro` (desabilitado, com nome de quem pegou).
- **Estados da tela:** `aguardando_jogadores` (< 3), `aguardando_prontos`, `pode_iniciar` (host vê CTA ativo), `iniciando`.

#### Preparação (transição)
- Animação de preparação (~9 s, pulável com toque ou Esc): o baralho é separado em três montes por tipo, cada monte é virado e embaralhado, uma carta de cada vai para o envelope (que é lacrado), o restante é juntado, embaralhado e distribuído em rodízio aos assentos; as sobras viram cartas públicas no centro e as suas cartas viram para cima em leque.
- Com `prefers-reduced-motion`: fade direto para a partida com resumo "Você recebeu N cartas".

#### Partida (tela principal)
Layout desktop:

```
┌───────────────┬────────────────────────────────┬──────────────────┐
│  Log de jogo  │            Tabuleiro           │ Bloco do detetive│
│ (linha do     │   (zoom, pan, cômodos, peões,  │  (grade 21 × N)  │
│  tempo)       │    armas, casas alcançáveis)   │                  │
├───────────────┴────────────────────────────────┴──────────────────┤
│  Ordem de turno + timer │   Mão de cartas (leque)   │ Barra de ações │
└───────────────────────────────────────────────────────────────────┘
```

- **Barra de turno:** avatares em ordem, anel de timer no ativo, status de cada um (`ativo`, `aguardando`, `eliminado`, `ausente`, `desconectado`, `refutando`).
- **Barra de ações** (contextual, ver 7.2): "Rolar dados", "Passagem secreta", "Permanecer", "Palpitar", "Acusar", "Encerrar vez".
- **Cartas públicas:** faixa discreta acima da mão, rotulada "Cartas na mesa".

Mobile: tabuleiro em tela cheia; mão compacta embaixo; bloco e log em bottom sheets acionados por botões flutuantes; barra de ações fixa sobre a mão.

#### Painel de palpite (modal/sheet)
- Três slots: **Suspeito** (seleção), **Arma** (seleção), **Cômodo** (preenchido e travado).
- Cada opção mostra um indicador discreto do estado no bloco do detetive (✗/✓/?), sem bloquear a escolha.
- Botões: "Confirmar palpite" (ativo só com os dois slots preenchidos), "Cancelar".
- **Estados:** `vazio`, `parcial`, `completo`, `enviando`, `erro`.

#### Refutação
Três perspectivas da mesma etapa:

| Perspectiva | O que vê |
|---|---|
| **Palpitador** | Linha de consulta passando pelos jogadores (cada um acende e recebe ✗ ou ✓). Ao final: a carta revelada com virada 3D, ou o banner "Ninguém pôde refutar". |
| **Refutador** | Modal com o palpite e suas cartas correspondentes destacadas; as outras cartas da mão aparecem desabilitadas. Timer de escolha. Botão "Mostrar esta carta". |
| **Demais** | Mesma linha de consulta, mas o final mostra "Íris mostrou uma carta a Otávio" com o verso da carta. |

- **Estados:** `consultando(i)`, `aguardando_escolha`, `carta_revelada`, `nao_refutado`.
- **Cena do palpite (para a mesa toda):** cada palpite abre uma cena curta (~2 s) antes de as peças serem trazidas. A carta do personagem de quem sugere entra grande, com o nome dele e um brilho na cor do suspeito; ao lado, as três cartas entram em leque, e embaixo aparece a frase "Suspeito, com arma, em cômodo". Há as tags "à distância" e "sob cortina de fumaça". Com Cortina de fumaça, a mesa vê três versos na névoa; só quem sugeriu vê o trio. No fim da refutação vem uma cena rápida (~1,5 s): um verso de carta voa da carta do personagem de quem refutou até a de quem sugeriu, com o selo "Íris mostrou uma carta a Otávio"; ou a carta de quem sugeriu aparece com o selo "Ninguém pôde refutar!". Na ativação de trunfo, a carta de quem ativou e a do alvo ladeiam a carta do trunfo. O selo não aparece para quem sugeriu, porque a virada 3D da carta já cumpre esse papel. As duas entram na fila de animações e fecham sozinhas; clique ou Esc pulam, e com movimento reduzido ficam estáticas.

#### Acusação
- Acesso pelo botão "Acusar" (estilo vinho).
- **Passo 1 — Montagem:** três slots (suspeito, arma, cômodo), todos livres. Pré-preenchimento opcional com sugestões do bloco ("Envelope" marcado).
- **Passo 2 — Confirmação:** tela escura, aviso claro: "Se errar, você será eliminado." Botão "Acusar" exige pressionar e segurar (1,2 s) ou confirmar por digitação, conforme configuração de acessibilidade.
- **Passo 3 — Revelação (para a mesa toda):** a acusação de qualquer jogador abre uma tela de suspense: a combinação acusada, o envelope tremendo, depois aberto, e as três cartas puxadas dele viradas, uma por vez. Elas só viram para quem pode ver a solução (todos, se acertou; só o acusador, se errou), com ✓/✗ contra o que foi acusado. Para os demais, uma acusação errada devolve as cartas ao envelope ainda viradas, e a tela fecha sozinha. Esc pula; o resultado abre em seguida.
- **Estados:** `montando`, `confirmando`, `revelando`, `acertou`, `errou`.

#### Resultado
- **Vitória:** retrato do vencedor, as três cartas do envelope, resumo da partida (turnos, palpites, refutações recebidas por jogador), botão "Revanche".
- **Derrota/sem vencedor:** mesmas informações com enquadramento neutro.
- **Para o eliminado durante a partida:** banner persistente "Você está fora — continue refutando" e o envelope visível só para ele num painel recolhível.

#### Como jogar
- **Entrada:** "Aprender jogando" cria uma partida Clássica real, sem limite de turno, contra dois bots fáceis. O jogador escolhe o personagem e confirma o início pelo lobby normal.
- **Percurso:** explica envelope, informação privada, mão, dados, movimento, palpite, refutação, bloco e a diferença entre palpite e acusação. Se o primeiro movimento não alcançar um cômodo, retoma no turno seguinte até o primeiro palpite.
- **Consistência:** a orientação deriva da projeção, dos eventos e das `affordances`; não decide regras nem usa um estado de jogo paralelo. Refresh, reconexão e ações legais fora da ordem retomam no passo compatível.
- **Saída:** pode ser pulado a qualquer momento. Ao concluir, a partida continua normalmente; a conclusão fica local e pode ser zerada nas configurações.
- A referência completa de regras continua disponível em texto.

#### Configurações
- Tema (escuro/claro/sistema), volume de música e efeitos, reduzir movimento, confirmação de acusação (segurar/digitar), auto-marcação do bloco, idioma.

### 6.3 Componentes e estados

| Componente | Estados |
|---|---|
| **Casa** | `default`, `alcancavel` (glow), `hover_caminho` (preview de trajeto), `ocupada`, `destino_selecionado`, `foco` |
| **Cômodo** | `default`, `ocupado_pelo_ativo`, `alcancavel` (porta destacada), `hover`, `passagem_disponivel`, `alvo_de_palpite` (pulso ao convocar peças) |
| **Peão** | `parado`, `movendo`, `ativo` (anel aceso), `convocado` (animação de transporte), `eliminado` (opacidade reduzida + ícone), `desconectado` (ícone de alerta) |
| **Marcador de arma** | `parado`, `movendo` |
| **Carta (frente)** | `default`, `hover` (elevação), `selecionada`, `desabilitada`, `destacada_para_refutacao`, `revelada` |
| **Carta (verso)** | `default`, `virando` |
| **Dados** | `ocioso`, `rolando`, `resultado`, `desabilitado` |
| **Botão** | `default`, `hover`, `pressionado`, `foco`, `desabilitado`, `carregando` |
| **Célula do bloco** | `vazio`, `nao_tem`, `tem`, `talvez`, `auto` (marcação automática, visualmente diferenciada), `foco` |
| **Avatar na barra de turno** | `aguardando`, `ativo`, `refutando`, `eliminado`, `ausente`, `desconectado`, `vencedor` |
| **Timer** | `normal`, `alerta` (≤ 15 s), `critico` (≤ 5 s), `pausado` |
| **Toast** | `info`, `sucesso`, `alerta`, `erro` |
| **Entrada do log** | `publica`, `privada` (ex.: "Você viu: Revólver de bolso", com ícone de cadeado) |

### 6.4 Feedback sensorial

| Momento | Visual | Som |
|---|---|---|
| Início do seu turno | Anel do avatar acende, barra de ações entra | Tique curto |
| Rolagem | Dados rolam 600 ms | Dados em superfície |
| Movimento | Peão desliza casa a casa | Passos leves |
| Entrar em cômodo | Cômodo ilumina | Porta |
| Palpite | Peças convocadas voam para o cômodo | Deslize |
| Carta revelada a você | Virada 3D + brilho | Papel |
| Ninguém refutou | Banner dourado | Acorde suspenso |
| Acusação | Tela escurece, foco central | Acorde grave |
| Vitória | Revelação + destaque do vencedor | Resolução |
| Timer crítico | Anel em `--warning` pulsando | Tique acelerado |

---

## 7. O elo entre regras e UI

### 7.1 Princípio: o motor decide, a UI renderiza

- O servidor é a **fonte da verdade**. A UI nunca deduz se uma ação é válida a partir de suas próprias regras; ela recebe da projeção um conjunto de **affordances** (ações disponíveis) e as renderiza.
- A UI pode calcular **previews** (ex.: caminho até a casa sob o cursor) para resposta instantânea, mas o comando enviado é revalidado.
- Toda mudança visível nasce de um **evento**. A UI não move peças por conta própria.

### 7.2 Projeção por jogador (view model)

O que cada cliente recebe após cada evento:

```ts
type PlayerView = {
  matchId: string;
  version: number;
  phase: MatchPhase;                 // Lobby | EmAndamento | ...
  turn: {
    activePlayerId: string;
    state: TurnState;                // EscolhendoMovimento | Movendo | ...
    deadline: string;                // ISO, timer do estado atual
    dice?: [number, number];
  };
  me: {
    playerId: string;
    suspectId: string;
    status: "ativo" | "eliminado" | "ausente" | "vencedor";
    hand: CardId[];
    seenCards: { cardId: CardId; fromPlayerId: string; turn: number }[];
    envelope?: Solution;             // só se eliminado ou fim de jogo
  };
  publicCards: CardId[];
  players: PublicPlayer[];           // nome, suspeito, status, conexão, nº de cartas
  board: {
    pawns: Record<SuspectId, Position>;
    weapons: Record<WeaponId, RoomId>;
  };
  affordances: Affordances;          // ver abaixo
  refutation?: RefutationView;       // filtrado por perspectiva
  log: LogEntry[];                   // já filtrado (entradas públicas + privadas minhas)
};

type Affordances = {
  canRoll: boolean;
  canUsePassage: { to: RoomId } | null;
  canStay: boolean;
  reachable?: Position[];            // após rolar
  canSuggest: boolean;
  suggestionRoom?: RoomId;
  canAccuse: boolean;
  canEndTurn: boolean;
  mustShowCard?: { options: CardId[]; deadline: string };
};
```

### 7.3 Estado do turno → UI

| Estado do motor | Para o jogador ativo | Para os demais |
|---|---|---|
| `InicioTurno` | Toast "Sua vez", som, câmera centraliza no peão | Avatar do ativo acende |
| `EscolhendoMovimento` | Botões: Rolar, Passagem (se `canUsePassage`), Permanecer (se `canStay`), Acusar, Encerrar | "Aguardando Íris…" |
| `Movendo` | Dados mostram resultado; casas `reachable` com glow; hover mostra caminho; clique envia `MoveTo` | Veem os dados; não veem as casas alcançáveis |
| `NoComodo` | Cômodo iluminado; botões: Palpitar (se `canSuggest`), Acusar, Encerrar | Veem o peão no cômodo |
| `NoCorredor` | Botões: Acusar, Encerrar | — |
| `MontandoPalpite` | Painel de palpite aberto | "Íris está formulando um palpite…" |
| `AguardandoRefutacao` | Linha de consulta, mão travada | Linha de consulta; o refutador vê o modal de escolha |
| `PosPalpite` | Resultado no log; botões: Acusar, Encerrar | — |
| `Acusando` / `ConfirmandoAcusacao` | Fluxo de acusação | "Íris está fazendo uma acusação…" (tensão; opcional) |
| `Eliminado` | Revelação privada do envelope; banner permanente | "Íris errou a acusação e está fora" |
| `Vitoria` | Tela de resultado | Tela de resultado |
| `FimTurno` | Barra de ações sai | Próximo avatar acende |

### 7.4 Comando ← interação

| Interação na UI | Pré-condição visual (vinda da projeção) | Comando | Feedback otimista? |
|---|---|---|---|
| Clicar "Rolar dados" | `affordances.canRoll` | `RollDice` | Animação de dados começa; valor final vem do servidor |
| Clicar numa casa com glow | casa ∈ `reachable` | `MoveTo(path)` | Sim: peão começa a deslizar; reverte se rejeitado |
| Clicar porta de cômodo alcançável | porta ∈ `reachable` | `MoveTo(path)` | Sim |
| Clicar "Passagem secreta" | `canUsePassage` | `UseSecretPassage` | Sim |
| Clicar "Permanecer" | `canStay` | `StayInRoom` | Sim |
| Confirmar no painel de palpite | `canSuggest`, 2 slots preenchidos | `MakeSuggestion` | Não: aguarda evento (é público e afeta outros) |
| Escolher carta na refutação | carta ∈ `mustShowCard.options` | `ShowCard` | Não |
| Segurar "Acusar" | `canAccuse` | `ConfirmAccusation` | Não: revelação só com resposta do servidor |
| Clicar "Encerrar vez" | `canEndTurn` | `EndTurn` | Sim |
| Marcar célula do bloco | sempre | `UpdateNotebook` | Sim (local-first) |

**Regra de UI:** um controle cujo affordance é falso fica **desabilitado com motivo** acessível (tooltip/aria-describedby), por exemplo "Você já palpitou neste cômodo no turno anterior". O motivo vem do servidor (`reason` em cada affordance negada) para manter a regra num único lugar.

### 7.5 Evento → UI

| Evento | Efeito na UI | Log | Bloco (auto) |
|---|---|---|---|
| `MatchStarted` | Animação de preparação | "A partida começou." | Mão e cartas públicas |
| `DiceRolled` | Dados animam até o valor | "Íris tirou 7." | — |
| `PawnMoved` | Peão desliza pelo `path` | "Íris foi para a Biblioteca." (só ao entrar em cômodo) | — |
| `SuggestionMade` | Slots do palpite aparecem para todos | "Íris sugere: Coronel, com o revólver, na Biblioteca." | — |
| `PawnSummoned` / `WeaponMoved` | Peças voam até o cômodo | — | — |
| `PlayerCouldNotRefute` | ✗ no avatar na linha de consulta | "Henrique não pôde refutar." | ✗ nas 3 cartas na coluna dele |
| `RefutationRequested` (refutador) | Modal de escolha | — | — |
| `CardShown` (palpitador) | Carta vira para o jogador | 🔒 "Odette lhe mostrou: Revólver de bolso." | ✓ na coluna de Odette |
| `CardShown` (outros) | Verso da carta passa de um avatar ao outro | "Odette mostrou uma carta a Íris." | — |
| `SuggestionUnrefuted` | Banner dourado | "Ninguém pôde refutar." | ✗ nas colunas consultadas |
| `AccusationFailed` (acusador) | Revelação privada | 🔒 "A solução era…" | Coluna Envelope preenchida |
| `PlayerEliminated` | Avatar/peão em estado eliminado | "Íris está fora." | — |
| `MatchWon` | Tela de resultado | "Íris resolveu o caso." | — |

### 7.6 Fila de animação e consistência

- Eventos chegam mais rápido do que animações terminam. A UI mantém uma **fila de animação**: o estado lógico é aplicado imediatamente, a apresentação consome a fila em ordem.
- Interações ficam bloqueadas enquanto houver animação **relevante para a decisão** (ex.: o jogador não pode escolher destino antes de ver o valor dos dados).
- **Pular animação:** toque/tecla Esc avança a fila até o estado atual.
- **Reconexão:** o cliente pede um snapshot (`PlayerView` completa) e descarta a fila. Nenhuma animação é reexecutada.
- **Lacuna de versão:** se `event.version` > `local.version + 1`, o cliente pede snapshot.
- **Rejeição de comando otimista:** reverte a apresentação com animação curta e mostra toast com o `reason`.

### 7.7 Timers

- O servidor envia `deadline` absoluto; o cliente calcula o restante com o relógio sincronizado (offset medido na conexão).
- A UI muda o estado visual do timer em 15 s e 5 s.
- O timeout é **sempre** decidido pelo servidor; o cliente nunca envia "acabou o tempo".

### 7.8 Acessibilidade ligada às regras

| Regra / estado | Tradução acessível |
|---|---|
| Início do seu turno | Anúncio em `aria-live="assertive"`: "Sua vez. Você pode rolar os dados ou acusar." |
| Casas alcançáveis | Navegação por setas restrita às casas alcançáveis; Enter move. Lista alternativa "Destinos possíveis" com distância. |
| Refutação recebida | Anúncio com o nome da carta e de quem mostrou. |
| Affordance negada | Botão com `aria-disabled` e descrição do motivo. |
| Eventos públicos | Anunciados em `aria-live="polite"`, um por vez, a partir do log. |
| Cores de suspeito | Sempre acompanhadas de ícone e nome. |
| Acusação | Alternativa à ação de segurar: digitar "ACUSAR". |

---

## 8. Casos de borda

| Situação | Comportamento |
|---|---|
| Palpite cita o suspeito do próprio palpitador | Válido. O peão já está no cômodo; nenhum transporte. |
| Palpite cita um suspeito não controlado | Válido. O peão é transportado normalmente. |
| Palpite cita suspeito de jogador eliminado | Válido. O peão é transportado; o eliminado não ganha "permanecer" (não tem turnos). |
| Jogador transportado escolhe rolar mesmo assim | Permitido. "Permanecer" é opção, não obrigação. |
| Todas as portas de um cômodo bloqueadas | Jogador pode usar passagem secreta (se houver), acusar ou encerrar. |
| Refutador desconecta durante a escolha | Timer de refutação segue; ao expirar, carta válida aleatória. |
| Jogador ativo desconecta | Timer de turno segue; ao expirar, turno encerrado. |
| Palpitador desconecta antes de ver a carta | A carta fica registrada em `seenCards` e aparece ao reconectar. |
| Dois comandos simultâneos do mesmo jogador | `clientSeq` + `expectedVersion`: o segundo é rejeitado com `STALE_VERSION`. |
| Acusação durante refutação pendente | Bloqueada (`REFUTATION_PENDING`). |
| Jogador eliminado é o único com uma carta do palpite | Ele refuta normalmente. |
| Todos menos um eliminados | Conforme `lastStandingWins` (ver 3.8). |
| Host sai do lobby | Host passa ao jogador mais antigo na sala. |
| Host sai durante a partida | Funções de host (pausar) passam ao próximo; a partida segue. |
| Número de jogadores cai abaixo de 3 durante a partida | A partida continua; jogadores ausentes seguem refutando via timeout. |

---

## 9. Arquitetura de referência

### 9.1 Camadas

```mermaid
flowchart TB
    subgraph Cliente
        UI[Componentes de UI]
        VM[Store da projeção + fila de animação]
        NB[Bloco do detetive local-first]
    end
    subgraph Servidor
        GW[Gateway WebSocket]
        APP[Serviço da partida: comandos, timers, conexão]
        ENG[Motor puro: estado + comando → eventos]
        PRJ[Projetor: estado + evento → PlayerView por jogador]
        STORE[(Event store / snapshot)]
    end
    UI --> VM
    VM -- comandos --> GW
    GW --> APP --> ENG
    ENG -- eventos --> STORE
    ENG -- eventos --> PRJ
    PRJ -- projeções --> GW --> VM
    NB -. sincroniza só com o dono .-> GW
```

### 9.2 Motor puro

- Função determinística: `decide(state, command) -> events | error` e `apply(state, event) -> state`.
- Aleatoriedade (envelope, embaralhamento, dados) vem de um RNG semeado registrado no evento, permitindo **replay** exato da partida.
- Sem I/O, sem relógio interno: timers são comandos sintéticos (`TimeoutExpired`) emitidos pelo serviço.
- Testável por tabela: dado estado X e comando Y, espera-se eventos Z.

### 9.3 Testes essenciais

- Invariantes (3.11) verificadas após cada `apply` em testes de propriedade.
- Distribuição de cartas para 3, 4, 5 e 6 jogadores.
- Ordem de refutação com eliminados e jogadores sem cartas correspondentes.
- Movimento: bloqueios, proibição de retorno, passagens, entrada em cômodo.
- Restrição de repetição de palpite.
- Projeção: nenhum `PlayerView` contém mão alheia ou carta mostrada a terceiros (teste de vazamento).

---

## 10. Apêndice: constantes e configuração

### 10.1 Constantes

| Constante | Valor |
|---|---|
| `MIN_PLAYERS` | 3 |
| `MAX_PLAYERS` | 6 |
| `DICE` | 2d6 |
| `TOTAL_CARDS` | 21 |
| `DEALT_CARDS` | 18 |
| `SUGGESTIONS_PER_TURN` | 1 |
| `ACCUSATIONS_PER_PLAYER` | 1 |
| `RECONNECT_GRACE` | 120 s |
| `AFK_TIMEOUTS` | 3 |

### 10.2 Configurações de sala (host)

| Chave | Padrão | Opções |
|---|---|---|
| `turnTimer` | 90 s | 60, 90, 120, sem limite |
| `refuteTimer` | 30 s | 15, 30, 60 |
| `autoRefuteSingle` | `false` | `true`/`false` |
| `publicFailedAccusation` | `true` | `true`/`false` |
| `lastStandingWins` | `false` | `true`/`false` |
| `botOnDisconnect` | `false` | `true`/`false` |
| `notebookAutoMark` | `true` | por jogador, não por sala |
| `spectators` | `false` | `true`/`false` |
| `broadcast` (modo transmissão) | `false` | `true`/`false` |

### 10.3 Itens em aberto

- ~~Layout exato do tabuleiro (coordenadas das casas, portas e casas iniciais).~~ Decidido: grade
  25×32 em `backend/src/solar_varela/domain/board/layout.py`, todos os cômodos 7×7 como a arte, seguindo a tabela de cômodos (3.1).
- ~~Comportamento dos bots (níveis de dificuldade e estratégia de dedução).~~ Decidido: dois
  níveis. **Normal** usa a dedução encadeada do bloco (cartas vistas, quem não refutou, "tem uma
  de {A,B,C}", tamanho da mão, eliminação por grupo), anda até o cômodo ainda possível mais
  próximo, pergunta por cartas desconhecidas e só acusa com o envelope fechado. **Fácil** usa só
  deduções diretas, às vezes escolhe destino ao acaso (30%) ou não dá palpite (15%). Ao refutar,
  ambos preferem repetir uma carta que o palpitador já viu. Bots veem apenas a própria projeção.
- Ranking, histórico de partidas e replays.
- Variante "dois envelopes".
