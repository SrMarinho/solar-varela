# Solar Varela — backend

Motor de regras + API HTTP (FastAPI). Python 3.11, gerenciado com **uv**.

## Camadas (Clean Architecture)

```
src/solar_varela/
  domain/          motor puro, sem I/O: ECS (World/componentes), systems de regra, eventos, engine
    ecs/           World mínimo serializável (entidades = strings, componentes = dataclasses)
    board/         layout do tabuleiro e pathfinding (BFS)
    systems/       lobby, turno, movimento, palpite/refutação, acusação, timeout, affordances
    engine.py      GameEngine.execute(state, cmd) -> (state, eventos) ; replay(eventos)
  application/     casos de uso, portas (Protocols), projeção por jogador, DTOs de comandos
  infrastructure/  SQLAlchemy async (snapshot + event store), Alembic, tokens, relógio, settings
  api/             FastAPI: rotas, DI (dishka), segurança, erros, export do OpenAPI
```

Dependências apontam para dentro; o domínio não conhece FastAPI nem banco.
Novo comando = novo handler num *system* (o engine não muda).

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/catalog` | Cartas e topologia do tabuleiro (público, cacheável) |
| POST | `/api/matches` | Cria sala → `{match_id, code, player_id, token}` |
| POST | `/api/matches/join` | Entra com código |
| POST | `/api/matches/{id}/commands?since=v` | Envia comando `{command, client_seq, expected_version?}` |
| GET | `/api/matches/{id}/view?since=v` | Polling: `{view, events}` ou 204 |
| WS | `/api/matches/{id}/ws` | Push da view a cada mudança (alternativa ao polling) |
| GET/PUT | `/api/matches/{id}/notebook` | Bloco do detetive (privado) |
| GET | `/api/matches/{id}/report` | Relatório de fim de partida (409 `MATCH_NOT_FINISHED` antes) |
| POST | `/api/auth/register`, `/login`, `/refresh`, `/logout` | Conta e sessão do jogador |
| POST | `/api/auth/verify-email`, `/forgot-password`, `/reset-password` | Verificação e recuperação |
| GET/PATCH | `/api/me` | Perfil privado e alteração do apelido |
| GET | `/api/me/stats`, `/api/me/history` | Métricas agregadas e histórico paginado |

Existem duas credenciais distintas: o access token da conta autentica `/api/me` e vincula
`POST /matches`; o token retornado pela partida autentica comandos, views e WebSocket. O refresh
token da conta fica em cookie `HttpOnly` e é rotacionado a cada uso.

Comandos de sala: `AddBot {difficulty: "facil"|"normal"}` e `RemoveBot {bot_id}` (anfitrião,
no lobby). Bots não têm token: só o servidor joga por eles (`application/bots`).

Relatório (`application/report`): montado do log completo quando a partida termina, por isso
pode revelar as mãos de todos. Traz resumo (duração, turnos, rodadas, turno médio/maior,
palpites, refutações automáticas, tempos esgotados, acusações), números por jogador (tempo
de turno, palpites, cartas vistas/mostradas, casas andadas, média dos dados, passagens,
convocações), destaques, quando cada carta do envelope entrou num palpite e linha do tempo.

## Tempo real (WebSocket)

Somente leitura; comandos continuam no `POST /commands`.

```
cliente → {"type":"auth","token":"…","since":12}   primeira mensagem, em até 5 s (token fora da URL)
cliente → {"type":"ping"}                            a cada ~5 s
cliente → {"type":"resync","since":12}
servidor → {"type":"update","data":ViewUpdate}       mesmo formato do GET /view
servidor → {"type":"pong","server_time":…,"version":12}
```

Códigos de fechamento: `4401` sem acesso/saiu, `4403` origem não permitida, `4404` partida
inexistente, `4408` não autenticou a tempo, `4409` substituído por conexão mais nova do mesmo
jogador, `4413` mensagem grande, `4429` flood, `1013` servidor cheio.

| Variável | Padrão | Uso |
|---|---|---|
| `SV_NOTIFIER` | `postgres` | `postgres` (LISTEN/NOTIFY, vários workers) ou `memory` (um processo) |
| `SV_WS_ENABLED` | `true` | Desliga a rota WebSocket (clientes caem no polling) |
| `SV_WS_EXTRA_ORIGINS` | `[]` | Origens extras aceitas no socket (ex.: URL do ngrok) |
| `SV_WS_MAX_CONNECTIONS` | `500` | Limite de sockets por processo |
| `SV_BOT_THINK_SECONDS` | `[0.8, 2.0]` | Pausa dos bots antes de agir |
| `SV_RATE_LIMIT_AUTH` | `10/minute` | Limite dos endpoints sensíveis de autenticação |
| `SV_WEB_BASE_URL` | `http://localhost:5173` | Base dos links enviados por e-mail |
| `SV_SMTP_HOST` | vazio | Servidor SMTP; vazio registra os links no log de desenvolvimento |
| `SV_SMTP_PORT` | `587` | Porta SMTP |
| `SV_SMTP_USERNAME` / `SV_SMTP_PASSWORD` | vazio | Credenciais SMTP |
| `SV_SMTP_FROM` | `Solar Varela <no-reply@solar-varela.local>` | Remetente |
| `SV_SMTP_STARTTLS` | `true` | Ativa STARTTLS |

## Banco local (cluster do projeto, sem Docker)

Se você já tem Postgres com usuário/senha, só crie os bancos `solar_varela` e
`solar_varela_test` e ajuste o `.env`. Para um cluster isolado do projeto:

```bash
initdb -D .pgdata -U solar --auth=scram-sha-256 --pwprompt -E UTF8 --locale=C
pg_ctl -D .pgdata -o "-p 5433 -c listen_addresses=localhost" -l pg.log start
createdb -h localhost -p 5433 -U solar solar_varela
createdb -h localhost -p 5433 -U solar solar_varela_test
# parar: pg_ctl -D .pgdata stop
```

`.pgdata/`, `.pgpass`, `pg.log` e `.env` são ignorados pelo git.

## Tarefas (poethepoet)

```bash
uv run poe dev       # uvicorn com reload
uv run poe test      # pytest (o suite de API usa SV_TEST_DATABASE_URL e trunca o banco de teste)
uv run poe cov       # cobertura
uv run poe lint      # ruff + format check + mypy --strict
uv run poe fmt       # formata
uv run poe migrate   # alembic upgrade head
uv run poe openapi   # regenera ../contracts/openapi.json
```
