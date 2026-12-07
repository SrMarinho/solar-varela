# O Caso do Solar Varela

Jogo de dedução digital para 3–6 jogadores (Rio de Janeiro, 1927). Implementa o
[GDD](docs/gdd.md) seguindo o [design system](docs/design-system.md).

<table>
  <tr>
    <th width="50%">Clássico</th>
    <th width="50%">Sexto Sentido</th>
  </tr>
  <tr>
    <td><img src="docs/media/gameplay.gif" alt="Partida clássica contra dois bots: criação da sala, lobby, distribuição das cartas e turnos no tabuleiro"></td>
    <td><img src="docs/media/sixth-sense.gif" alt="Partida no modo Sexto Sentido: escolha do trunfo e ativação do Furto"></td>
  </tr>
  <tr>
    <td>Sala com bots, distribuição das cartas, movimento, palpites e refutações.</td>
    <td>Escolha de 1 entre 3 trunfos, Intuição acumulando e um trunfo ativado (Furto).</td>
  </tr>
</table>

```
solar-varela/
  backend/            Python 3.11 + FastAPI + Postgres — motor de regras e API HTTP (camada comum)
  clients/web/        Vue 3 + TypeScript + PixiJS + GSAP — cliente web
  clients/godot/      Futuro cliente desktop (consome a mesma API)
  contracts/          openapi.json exportado do backend (fonte dos tipos dos clientes)
  docs/               GDD e design system
```

## Arquitetura

```mermaid
flowchart LR
    subgraph Clientes
        WEB[Vue web]
        GD[Godot desktop - futuro]
    end
    subgraph Backend
        API[FastAPI: rotas, auth, rate limit]
        APP[Casos de uso + projeção por jogador + relógio do servidor + bots]
        ENG[Motor puro ECS: decide/apply]
        DB[(Postgres: snapshot + event store + LISTEN/NOTIFY)]
    end
    WEB -- "POST /commands" --> API
    API -- "WebSocket /ws (push da view) ou GET /view?since=v (polling)" --> WEB
    GD -. mesma API .-> API
    API --> APP --> ENG
    APP --> DB
```

- **Motor puro (ECS + eventos):** `backend/src/solar_varela/domain`. Entidades (jogadores, peões,
  armas, cartas) com componentes de dados; *systems* com as regras (lobby, turno, movimento,
  palpite/refutação, acusação, timeout, affordances). `GameEngine.execute(state, command)`
  devolve novo estado + eventos; toda aleatoriedade fica registrada nos eventos (replay exato).
- **Projeção segura:** o cliente nunca recebe o estado completo. Cada jogador recebe um
  `PlayerView` filtrado + os eventos que pode ver (matriz de visibilidade do GDD 5.3).
  Há testes de vazamento.
- **Transporte plugável (adapters):** comandos sempre por `POST /commands`; a leitura chega por
  WebSocket (push) ou por polling `GET /view?since=version`. No web, `VITE_SYNC_TRANSPORT`
  escolhe `auto` (WebSocket com fallback para polling, padrão), `websocket` ou `polling` —
  stores e telas não sabem qual está em uso. O WebSocket reconecta sozinho (backoff com jitter,
  heartbeat, retomada por `since`). No servidor, a porta `ChangeBus` tem adaptadores Postgres
  (`LISTEN/NOTIFY`, vários workers) e em memória (`SV_NOTIFIER`).
- **Relógio no servidor:** um supervisor arma um timer por partida viva e dispara os prazos
  (turno, refutação, acusação) sob lock da partida, mesmo sem ninguém fazendo polling. O polling
  continua disparando prazos vencidos de forma preguiçosa.
- **Bots:** o anfitrião adiciona bots (Fácil/Normal) no lobby. Eles jogam no servidor usando
  só a própria `PlayerView` e os eventos que podem ver (mesma projeção de uma pessoa), pelos
  mesmos comandos validados. Opção de sala `bot_on_disconnect`: após 2 min desconectado, um bot
  joga pela pessoa até ela voltar.
- **Clientes só renderizam:** a UI usa `affordances` (ações permitidas + motivo quando negado)
  vindas do servidor; não reimplementa regra.

## Rodando localmente

Pré-requisitos: Python 3.11 + [uv](https://docs.astral.sh/uv/), Node 22+ e pnpm, PostgreSQL 16+.

```bash
# 1. Banco (exemplo com cluster local do projeto, porta 5433 — veja backend/README.md)
# 2. Backend
cd backend
cp .env.example .env            # ajuste usuário/senha
uv sync
uv run alembic upgrade head
uv run poe dev                  # http://127.0.0.1:8000  (docs em /docs)

# 3. Web
cd clients/web
pnpm install
pnpm dev                        # http://127.0.0.1:5173 (proxy /api -> :8000)
```

Abra 3 abas (cada aba é um jogador — as credenciais ficam no `sessionStorage`), crie a sala
numa, entre com o código nas outras — ou jogue sozinho adicionando bots no lobby.

### Jogar pela internet (ngrok)

Um túnel só basta: o Vite repassa `/api` e o WebSocket para o backend.

```bash
ngrok http 5173                                   # anote a URL https://xxxx.ngrok-free.app
# clients/web/.env.local
VITE_ALLOWED_HOSTS=.ngrok-free.app
# backend/.env (origem do navegador liberada para o WebSocket)
SV_WS_EXTRA_ORIGINS=["https://xxxx.ngrok-free.app"]
```

Reinicie backend e `pnpm dev`. O cliente usa `wss://` automaticamente quando a página é HTTPS;
o token vai na primeira mensagem do socket, nunca na URL.

## Testes

```bash
cd backend && uv run poe test && uv run poe lint      # motor, projeção, API (Postgres de teste)
cd clients/web && pnpm test && pnpm type-check && pnpm lint
cd clients/web && pnpm e2e                             # Playwright: 3 jogadores reais (stack rodando)
```

## Decisões tomadas

| Tema | Decisão |
|---|---|
| Sincronização | Adapters: WebSocket (push) com fallback para polling 1 s; versão incremental, retomada por `since` |
| Bots | Fácil/Normal no servidor, só com a projeção do próprio assento; substituto opcional de quem cai |
| Onboarding | Tutorial opcional numa partida Clássica real contra dois bots fáceis; retoma pelo estado do servidor |
| Escopo pendente | Sem som/trilha e pausa |
| Identidade | Conta opcional por e-mail/senha (Argon2id), perfil privado e histórico; casual continua aceitando convidados com token próprio da partida |
| Passagens secretas | GDD literal: Cozinha ↔ Escritório do Barão, Observatório ↔ Adega |
| Movimento | BFS até o valor dos dados (GDD 3.4 "BFS limitado"); pode parar antes em qualquer casa |
| Tabuleiro | 25×32, cômodos 7×7 (mesma escala da arte) com portas nas aberturas da arte, Saguão com entradas só ao norte e ao sul; servido em `GET /api/catalog` (fonte única p/ todos os clientes) |
| Timeouts | Timer no servidor por partida + disparo preguiçoso no polling; refutação pausa o relógio do turno (mín. 30 s após) |
| Acusação | Duas etapas: abrir (timer 20 s) → confirmar segurando 1,2 s ou digitando "ACUSAR" |
| Modos | Clássico ou **Sexto Sentido** (opcional, no lobby): trunfos pagos com Intuição, escolha 1 de 3 no início, sorteio extra a cada acusação errada (máx. 3); ver GDD 3.12 |

## Segurança (resumo)

- Projeção por jogador + testes de vazamento; eventos privados com audiência explícita.
- Comandos de cliente em *whitelist* (`CreateMatch`, `JoinLobby`, `TimeoutExpired` não podem ser forjados),
  validação estrita (`extra=forbid`, limites de tamanho), idempotência por `client_seq`.
- Tokens opacos com hash no banco; mesmo erro para token inválido e partida alheia.
- Rate limit por credencial/IP, headers de segurança, CORS restrito, OpenAPI/docs desligados em produção.
- Build web com CSP estrita (sem `unsafe-eval`; Pixi via `pixi.js/unsafe-eval`).
- Recomendações para produção: TLS obrigatório, servir web e API na mesma origem (ou ajustar `SV_CORS_ORIGINS`),
  enviar `frame-ancestors 'none'`/HSTS como header no host estático, Postgres com usuário de privilégio mínimo,
  rate limit com storage compartilhado (Redis) se houver mais de uma instância.

## Próximos passos sugeridos

Som/trilha, pausa, cliente Godot (ver `clients/godot/README.md`), storage de rate limit em
Redis e métricas de produção.
