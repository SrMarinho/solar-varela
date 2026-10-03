# O Caso do Solar Varela

Jogo de dedução digital para 3–6 jogadores (Rio de Janeiro, 1927). Implementa o
[GDD](docs/gdd.md) seguindo o [design system](docs/design-system.md).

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
        APP[Casos de uso + projeção por jogador + timeouts preguiçosos]
        ENG[Motor puro ECS: decide/apply]
        DB[(Postgres: snapshot + event store)]
    end
    WEB -- "POST /commands, GET /view?since=v (polling 1 s)" --> API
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
- **Sem WebSocket:** polling curto `GET /view?since=version` a cada 1 s (204 = sem mudanças).
  Os prazos (turno, refutação, acusação) disparam de forma preguiçosa na próxima requisição,
  sob lock da partida — o servidor sempre decide o timeout.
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
numa, entre com o código nas outras.

## Testes

```bash
cd backend && uv run poe test && uv run poe lint      # motor, projeção, API (Postgres de teste)
cd clients/web && pnpm test && pnpm type-check && pnpm lint
cd clients/web && pnpm e2e                             # Playwright: 3 jogadores reais (stack rodando)
```

## Decisões tomadas

| Tema | Decisão |
|---|---|
| Sincronização | Polling curto 1 s, versão incremental, 204 sem mudança |
| Escopo | MVP: sem bots, tutorial interativo, som, espectadores, pausa |
| Identidade | Anônima: token Bearer aleatório (256 bits) por jogador; só o hash SHA-256 é salvo |
| Passagens secretas | GDD literal: Biblioteca ↔ Adega, Estufa ↔ Observatório |
| Movimento | BFS até o valor dos dados (GDD 3.4 "BFS limitado"); pode parar antes em qualquer casa |
| Tabuleiro | 24×25, layout do mockup; servido em `GET /api/catalog` (fonte única p/ todos os clientes) |
| Timeouts | Preguiçosos (disparados na próxima requisição); refutação pausa o relógio do turno (mín. 30 s após) |
| Acusação | Duas etapas: abrir (timer 20 s) → confirmar segurando 1,2 s ou digitando "ACUSAR" |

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

Bots, tutorial interativo contra bots, som/trilha, pausa e espectadores, revanche no mesmo lobby,
cliente Godot (ver `clients/godot/README.md`), storage de rate limit em Redis.
