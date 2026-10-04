# Design System — "O Caso do Solar Varela" (edição moderna)
Jogo de dedução digital para 3–6 jogadores, inspirado em mistérios de mansão clássicos.

## Papel
Você é um designer de produto sênior especializado em jogos digitais e design systems. Construa o design system completo do jogo seguindo esta especificação. A interface deve ser **moderna, limpa, elegante e cinematográfica**: um produto digital de 2026 com alma de noir dos anos 20. A referência não é um tabuleiro físico de luxo, e sim apps premium de entretenimento (streaming, jogos indie de prestígio): superfícies escuras, tipografia forte, cor usada com intenção, movimento fluido. O Art Déco aparece como **assinatura geométrica**, nunca como ornamento pesado.

## Conceito e atmosfera
- **Cenário:** um solar Art Déco no Rio de Janeiro, noite chuvosa de 1927. Uma festa de gala termina com o anfitrião, o Barão Varela, encontrado morto.
- **Tradução moderna:** o noir vira contraste (luz e sombra como blocos de cor), o Art Déco vira grid, simetria e linhas finas, e a belle époque brasileira vira padrões geométricos discretos inspirados em azulejos.
- **Sensação:** sofisticação, foco, tensão silenciosa. O jogador deve sentir que está num thriller premium, não num museu.
- **Palavras-chave:** contraste, precisão, linha fina, dourado contido, silêncio, luz de recorte, chuva em desfoque.

## Princípios
1. **Clareza antes de ornamento.** Toda informação de jogo (vez, posição, cartas, palpites) é legível num relance.
2. **Um acento por tela.** O dourado guia o olhar; nunca compete consigo mesmo.
3. **Profundidade por camadas, não por textura.** Elevação vem de superfícies em tons progressivos e sombras suaves, não de madeira, papel ou metal simulados.
4. **Geometria Déco como assinatura.** Linhas finas, ângulos de 45°, leques e raios de sol simplificados aparecem em divisores, estados vazios e momentos de destaque.
5. **Movimento com propósito.** Toda animação comunica estado.

## Tokens de cor
Defina como CSS variables com dois temas. O escuro é o padrão.

```css
:root, [data-theme="dark"] {
  /* Superfícies */
  --bg: #0E0F12;            /* fundo da aplicação */
  --surface-1: #16181D;     /* painéis, tabuleiro */
  --surface-2: #1E2128;     /* cards, modais */
  --surface-3: #272B33;     /* hover, inputs */
  --border: #2F343D;        /* divisores, contornos */
  --border-strong: #4A505C; /* contornos de controles (≥3:1) */

  /* Texto */
  --text: #F3EFE6;          /* texto principal */
  --text-muted: #A9A49A;    /* texto secundário */
  --text-subtle: #7C786F;   /* metadados, apenas ≥14px */

  /* Marca */
  --accent: #D4AF6A;        /* dourado: foco, seleção, CTA primário */
  --accent-hover: #E6C88C;
  --on-accent: #1A1408;     /* texto sobre dourado */
  --accuse: #B23A48;        /* acusação, ações irreversíveis */
  --on-accuse: #FFFFFF;

  /* Feedback */
  --success: #3FAE7A;
  --warning: #E0A43A;
  --danger: #E5534B;
  --info: #4FA3A5;

  /* Foco */
  --focus-ring: #E6C88C;
}

[data-theme="light"] {
  --bg: #F7F4EE;
  --surface-1: #FFFFFF;
  --surface-2: #FBF9F5;
  --surface-3: #F0ECE4;
  --border: #E2DCD0;
  --border-strong: #9C9486;
  --text: #1A1714;
  --text-muted: #5F5A52;
  --text-subtle: #7A7469;
  --accent: #8A6A2B;
  --accent-hover: #6F5420;
  --on-accent: #FFFFFF;
  --accuse: #9E2A38;
  --on-accuse: #FFFFFF;
  --success: #2D7D57;
  --warning: #9A6A12;
  --danger: #B3352E;
  --info: #2F7476;
  --focus-ring: #6F5420;
}
```

Regras:
- Contraste mínimo AA (4.5:1) em todo texto funcional nos dois temas; 3:1 para texto ≥24px, ícones, contornos de controle e anel de foco.
- Dourado nunca é usado como cor de texto corrido; só em rótulos curtos, ícones, bordas de seleção e o CTA primário.
- Vinho (`--accuse`) é reservado à acusação e a ações irreversíveis.

## Tipografia (Google Fonts)
- **Display:** `Bodoni Moda` (600–700) para logotipo, títulos de tela e revelações. Alto contraste, tom Déco sem caricatura.
- **UI / corpo:** `Manrope` (400–700) para interface, botões, listas e textos longos.
- **Mono:** `JetBrains Mono` (400–500) para log de jogo, contadores, timestamps e dicas.
- Fallbacks: `Georgia, serif` para display; `system-ui, sans-serif` para UI; `ui-monospace, monospace` para mono.
- Rótulos de seção em caixa alta com tracking de 0.12em, tamanho 12px, peso 600.

Escala tipográfica:
| Token | Tamanho / altura | Família | Uso |
|---|---|---|---|
| display-xl | 64 / 68 | Bodoni Moda 700 | Revelação final, título do jogo |
| display-lg | 40 / 44 | Bodoni Moda 600 | Títulos de tela |
| heading | 24 / 30 | Manrope 700 | Títulos de painel e modal |
| subheading | 18 / 26 | Manrope 600 | Nomes de cartas, seções |
| body | 16 / 24 | Manrope 400 | Texto padrão |
| body-sm | 14 / 20 | Manrope 500 | Metadados, legendas |
| label | 12 / 16 | Manrope 600, caixa alta | Rótulos de seção, selos |
| mono | 14 / 20 | JetBrains Mono 400 | Log, dicas, números |

## Espaçamento, raios, elevação
- **Espaçamento (base 4px):** 4, 8, 12, 16, 24, 32, 48, 64.
- **Raios:** `--radius-sm: 6px` (chips, inputs), `--radius-md: 10px` (botões, cartas), `--radius-lg: 16px` (painéis, modais), `--radius-full: 9999px` (avatares, badges).
- **Elevação:**
  - `--shadow-1: 0 1px 2px rgb(0 0 0 / .30)` cards em repouso
  - `--shadow-2: 0 6px 16px rgb(0 0 0 / .35)` hover, carta levantada
  - `--shadow-3: 0 18px 48px rgb(0 0 0 / .50)` modais, revelação
  - No tema claro, reduza a opacidade das sombras pela metade.
- **Glow de destaque:** `0 0 0 1px var(--accent), 0 0 24px rgb(212 175 106 / .25)` para seleção ativa e casas alcançáveis.

## Assinatura visual Déco
- **Linha fina:** 1px em `--border`, com variação dourada em momentos de destaque.
- **Cantos chanfrados:** cartas e painéis de destaque usam um corte de 45° em um ou dois cantos (via `clip-path`) em vez de molduras escalonadas.
- **Leque e raio de sol:** apenas em estados vazios, telas de carregamento, divisores de seção e na tela de acusação. Geometria simples, traço único.
- **Padrão de azulejo:** grade geométrica de baixíssimo contraste (3–5% de opacidade) como fundo de cômodos específicos.
- **Monograma "V":** versão geométrica de traço único, usada no verso das cartas, no envelope do crime e no ícone do app.
- **Atmosfera:** um único efeito de chuva em desfoque no menu principal (vídeo ou canvas leve, pausável). Sem grão de filme, vinhetas ou texturas no restante da interface.

## Iconografia
- Ícones de linha com traço de 1.5px, cantos retos, grid 24px, desenhados sob medida ou derivados de um set de linha consistente e ajustados à geometria Déco.
- Armas e cômodos têm ícones próprios além das ilustrações.
- Nada de emoji como ícone.

## Elenco (cor de assinatura de cada suspeito)
As cores foram ajustadas para se distinguirem também por luminosidade. Cor nunca é o único diferenciador: cada suspeito tem ícone, inicial e nome.

| Suspeito | Descrição | Cor | Ícone |
|---|---|---|---|
| Condessa Celeste Varela | viúva do Barão, gélida e calculista | `#C2415A` carmim | coroa |
| Coronel Otávio Brandão | militar reformado, endividado | `#E0B04A` âmbar | medalha |
| Dr. Henrique Salles | médico da família | `#3E8FB0` azul-aço | estetoscópio |
| Madame Odette Lumière | cantora de cabaré francesa | `#9A6BC4` lavanda | pluma |
| Srta. Íris Monteiro | secretária ambiciosa | `#4FB286` jade | caneta-tinteiro |
| Sr. Bento Arruda | mordomo há 30 anos | `#9AA0A8` prata | sino de serviço |

Cada suspeito tem:
- **Retrato:** ilustração editorial moderna (formas chapadas, luz de recorte forte, paleta limitada à cor de assinatura + neutros), recortada em círculo ou arco Déco.
- **Peão:** disco com a cor de assinatura, ícone ao centro e anel externo que acende quando é a vez do jogador.
- **Token de cor** derivado: tom cheio, tom 15% para fundos e versão de texto com contraste AA.

## Armas
Abridor de cartas de prata, frasco de arsênico, revólver de bolso, cordão de cortina, estatueta de bronze, bengala com castão de marfim.
Estilo: ilustração de objeto isolado em vista ¾, sombreamento simples em 2–3 tons, sobre fundo neutro. Acompanha um ícone de linha para uso em tamanhos pequenos.

## Cômodos do tabuleiro
Biblioteca, Salão de Baile, Estufa Tropical, Adega, Observatório, Sala de Música, Cozinha, Escritório do Barão e Galeria de Retratos. O Saguão central guarda o envelope do crime; suas casas são de corredor e ele só abre ao norte e ao sul.
- Visão de cima, plana (top-down), com plantas baixas estilizadas e móveis simplificados em formas geométricas.
- Cada cômodo tem um matiz próprio aplicado com baixa saturação sobre `--surface-1`, e um ícone identificador.
- Corredores como grade de casas com bordas finas; casas alcançáveis recebem o glow de destaque.
- Passagens secretas: triângulo dourado no canto do cômodo, já desenhado na arte.
- Portas: o piso da porta fica atrás da arte e aparece pela abertura da parede, com soleira dourada.
- Armas: token em disco marfim com anel dourado; ao chegar num cômodo por palpite, o anel pulsa.
- Cômodo ocupado pelo jogador ativo ganha leve aumento de luminosidade e borda em `--accent`.

## Componentes
Documente todos com estados: default, hover, pressionado, selecionado, desabilitado, foco e carregando (quando aplicável).

1. **Tabuleiro:** canvas com zoom e pan, grade de casas, cômodos clicáveis, minimapa opcional no mobile.
2. **Carta:** proporção 63×88mm (5:7), `--radius-md`, um canto chanfrado. Frente com ilustração, nome e selo de tipo (suspeito, arma, cômodo) diferenciado por ícone e cor. Verso escuro com monograma "V" e padrão de raio de sol em linha fina.
3. **Bloco do detetive:** tabela digital limpa com linhas por carta e colunas por jogador. Marcações por estado (descartado, confirmado, suspeita) com ícone + cor, nunca só cor. Campo de nota livre por linha.
4. **Dados:** dois dados com faces chapadas e pips em `--text`; animação curta de rolagem com resultado destacado.
5. **Botões:**
   - Primário: fundo `--accent`, texto `--on-accent`, `--radius-md`, altura 44px.
   - Secundário: contorno `--border-strong`, fundo transparente, texto `--text`.
   - Fantasma: apenas texto, para ações terciárias.
   - Acusação: fundo `--accuse`, texto `--on-accuse`, exige confirmação em duas etapas.
6. **Modais e sheets:** superfície `--surface-2`, `--radius-lg`, `--shadow-3`, fundo com desfoque (backdrop-filter). No mobile, viram bottom sheets.
7. **Painel de palpite:** três slots em fileira (suspeito, arma, cômodo) com borda tracejada quando vazios; a carta escolhida encaixa com animação. O cômodo vem preenchido e travado pela posição do jogador.
8. **Refutação:** carta virada para o jogador que palpitou; os demais veem apenas "Fulano mostrou uma carta".
9. **Tela de acusação final:** fundo `--bg` quase preto, foco de luz radial suave, envelope geométrico que treme, se abre e solta as três cartas viradas, uma por vez; elas viram em sequência para quem pode ver a solução. Vale para a acusação de qualquer jogador.
10. **Log de jogo:** linha do tempo em `JetBrains Mono`, com avatar do suspeito, ação e horário; filtrável por jogador.
11. **HUD do jogador:** avatar do suspeito, nome, indicador de vez e mão de cartas em leque inferior, com zoom no hover/toque.
12. **Indicadores:** badge de vez, timer de turno (anel circular), toasts para eventos de jogo.

## Movimento
Tokens:
- `--ease-out: cubic-bezier(0.22, 1, 0.36, 1)` padrão
- `--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1)` transições de tela
- `--dur-fast: 120ms` hover, foco
- `--dur-base: 220ms` estados, entrada de cards
- `--dur-slow: 420ms` virada de carta, troca de tela
- `--dur-reveal: 900ms` revelação final

Comportamentos:
- Cartas viram em 3D (rotateY) com um brilho linear rápido cruzando a superfície.
- Peões deslizam casa a casa com easing, sem saltos elásticos.
- Transições entre telas por fade + leve escala (0.98 → 1).
- Revelações usam máscara radial que se expande do centro.
- `prefers-reduced-motion`: troque tudo por fades de 150ms e desligue a chuva.

## Som (diretrizes)
Trilha ambiente com jazz eletrônico/lo-fi minimalista, chuva suave, tique sutil a cada turno, cliques curtos e secos na UI, cartas com som de deslize leve e um acorde grave e prolongado na acusação. Volume e mudo acessíveis em todas as telas.

## Responsividade e acessibilidade
- **Desktop (≥1200px):** tabuleiro central, bloco do detetive em painel lateral direito recolhível, mão de cartas embaixo, log à esquerda.
- **Tablet (768–1199px):** tabuleiro central, bloco e log em abas num painel lateral.
- **Mobile (<768px):** tabuleiro em tela cheia com zoom e pan, bloco e log em bottom sheets, mão de cartas compacta com expansão por toque.
- Áreas de toque de no mínimo 44×44px.
- Foco visível: anel de 2px em `--focus-ring` com 2px de offset, sempre.
- Navegação completa por teclado no tabuleiro (setas para casas, Enter para mover).
- Leitores de tela: cada casa, carta e ação com rótulo descritivo; eventos de jogo anunciados via live region.
- Cor nunca é o único diferenciador.

## Faça / Não faça
**Faça:** contraste forte, hierarquia tipográfica clara, dourado com parcimônia, geometria Déco como detalhe, superfícies em camadas, movimento que explica o estado.
**Não faça:** texturas simuladas (madeira, papel, couro, metal), skeuomorfismo, gradientes azul-roxo, neon, glassmorphism exagerado, emoji como ícone, mais de um acento competindo por tela.

## Entregáveis esperados
1. Tokens (cores nos dois temas, tipografia, espaçamento, raios, elevação, movimento) em CSS variables e JSON.
2. Biblioteca de componentes com todos os estados documentados.
3. Telas: menu principal, lobby, tabuleiro em jogo, palpite, refutação, acusação, vitória/derrota, nos três breakpoints.
4. Guia de ilustração para retratos, armas, cômodos e iconografia.