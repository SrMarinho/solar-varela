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
| GET/PUT | `/api/matches/{id}/notebook` | Bloco do detetive (privado) |

Autenticação: `Authorization: Bearer <token>`.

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
