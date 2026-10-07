# Pistas do caso (dicas durante a partida)

## Contexto
O usuário quer dicas narrativas durante a partida, como "No corpo não havia perfurações". Cada dica é sempre verdadeira e descarta do envelope 1 ou mais cartas. Vale em todos os modos (Clássico e Sexto Sentido), e o anfitrião pode desligar.

Decisões do usuário:
- **ritmo:** uma pista a cada 3 rodadas, no máximo 3 por partida, no início das rodadas 4, 7 e 10;
- **exibição:** cena curta de ~2 s ("Nova pista") e depois uma lista fixa "Pistas do caso"; também entra no registro e no bloco;
- **padrão:** ligada nas salas novas.

## Backend (`backend/src/solar_varela/`)

### 1. Novo `domain/hints.py`: catálogo e sorteio
- Tipo `Hint(id, kind: "weapon"|"room"|"suspect", text, excluded: frozenset[str])`.
- `HINTS` tem ~20 pistas, todas com texto em PT-BR no tom noir:
  - **Armas:**

    | Texto | Descarta |
    |---|---|
    | "No corpo não havia perfurações." | abridor, revolver |
    | "O exame não encontrou veneno algum." | arsenico |
    | "Não havia marcas no pescoço da vítima." | cordao |
    | "Nenhum osso quebrado, nenhum hematoma." | estatueta, bengala |
    | "Ninguém ouviu um disparo naquela noite." | revolver |
  - **Cômodos:**

    | Texto | Descarta |
    |---|---|
    | "As passagens secretas estavam trancadas por dentro." | adega, observatorio, cozinha, escritorio |
    | "Não havia terra nem folhas nos sapatos da vítima." | estufa |
    | "As roupas da vítima não cheiravam a vinho." | adega |
    | "Nenhum cheiro de comida nas roupas da vítima." | cozinha |
    | "O piano estava fechado e empoeirado." | musica |
    | "Nenhum livro fora do lugar." | biblioteca |
    | "O telescópio continuava coberto." | observatorio |
    | "Os retratos da galeria estavam intactos." | galeria |
    | "O assoalho do salão estava encerado e sem marcas." | salao |
    | "O cofre do Barão seguia lacrado." | escritorio |
  - **Suspeitos:**

    | Texto | Descarta |
    |---|---|
    | "O culpado não tinha conhecimento médico." | henrique |
    | "Não havia perfume francês no ar." | odette |
    | "O golpe não foi de quem tem treino militar." | otavio |
    | "Uma testemunha viu o vulto: era um homem." | celeste, odette, iris |
    | "Uma testemunha viu o vulto: era uma mulher." | otavio, henrique, bento |
- `pick(state, rng, given) -> Hint | None`:
  - só considera pistas cujo `excluded` não toca o envelope, que ainda não saíram e que descartam pelo menos 1 carta nova (fora das cartas públicas e do que pistas anteriores já descartaram);
  - alterna as categorias: prefere uma categoria ainda não usada, então 3 pistas tendem a cobrir arma, cômodo e suspeito;
  - sorteia com `d.rng`, o que mantém o replay determinístico.

### 2. Evento `CaseHintRevealed(hint_id, card_ids: tuple, round: int)`
- Público (sem `audience`), em `domain/events.py`.
- No `evolver.py`, o applier acrescenta `hint_id` em `state.hints_given`.
- O campo novo em `state.py` usa `to_dict`/`from_dict` com `data.get("hints_given", [])`, seguindo o padrão de `round_start_version`.
- `card_ids` vai gravado no evento, então nem o cliente nem o replay recalculam nada.

### 3. Momento: `domain/systems/turn.py::_start`
- Antes de `TurnStarted`, se `state.settings.case_hints` estiver ligado:
  - `round = (number - 1) // len(turn_order) + 1`;
  - quando `(number - 1) % len(turn_order) == 0` e a rodada estiver em `HINT_ROUNDS = (4, 7, 10)`, emite a pista.
- Fica num helper em `hints.py` (`maybe_reveal(d, number)`), no mesmo estilo de `dealer.py`.

### 4. Configuração `case_hints: bool = True`
O fluxo é o de sempre:
- `domain/settings.py`;
- `SettingsPatch` em `application/client_commands.py`;
- `SettingsView` em `application/projection/view.py`.

Depois, regenerar `contracts/openapi.json` e o `schema.d.ts`.

### 5. Texto no log, bots e relatório
- **Log:** em `application/projection/log_formatter.py`, `CaseHintRevealed` vira `"Nova pista: {texto}"`, buscando o texto em `HINTS_BY_ID`.
- **Bots:** em `application/bots/knowledge.py`, o `_ANSWERS` ganha `CaseHintRevealed`, que marca ✗ no envelope para cada `card_id`. O `resolve()` já fecha os grupos.
- **Relatório:** em `application/report/builder.py`, um handler `_hint` faz `run.mark(at, "hint", None, texto)` na linha do tempo. A análise (`analysis/report.py`) não muda; o evento fica fora de `INFO_EVENTS`.

### 6. Testes: novo `tests/domain/test_hints.py`
- Uma pista nunca descarta carta do envelope (≥200 seeds × 3 a 6 jogadores, avançando turnos até a rodada 10).
- Saem no máximo 3, só nas rodadas 4, 7 e 10.
- Com `case_hints=False`, nenhuma pista sai.
- Replay determinístico: `replay` reproduz o mesmo estado.
- `pick` respeita "carta nova" e a alternância de categoria.
- Em `tests/application`, o bot marca ✗ no envelope depois da pista (padrão de `test_bot_play`).
- O relatório tem a entrada `hint`.

## Front (`clients/web/src/`)

### 7. Bloco
- `domain/notebook.ts::deriveAutoMarks` ganha `case 'CaseHintRevealed'`, que marca `nao_tem` no `ENVELOPE` para cada `card_id`. É público, então não filtra por jogador.
- Teste novo em `domain/__tests__/notebook.spec.ts`.

### 8. Cena "Nova pista": novo `features/hints/CaseHintScene.vue`
- Mesmo padrão de `features/suggestion/SuggestionScene.vue`: `animation.on`, pular, reduced motion, z-index 72.
- Acrescentar `'CaseHintRevealed'` ao `ANIMATED` de `stores/animation.ts`. Não é bloqueante.
- Visual (~2,2 s):
  - um bilhete de papel envelhecido entra girando levemente, com o título "Nova pista" e o texto em fonte display, entre aspas;
  - embaixo, as cartas descartadas (`GameCard` sm) com um ✗ vermelho carimbado em cada uma.
- Montar em `features/match/MatchView.vue`.

### 9. Lista fixa: novo `features/hints/CaseHintsList.vue`
- Deriva de `match.events`, filtrando `CaseHintRevealed`; o texto é `event.text` sem o prefixo, ou um `data.text`.
- Mostra "Pistas do caso (n/3)": cada pista em uma linha com as cartas descartadas em miniatura (xs).
- Se não há pista ainda: "A primeira pista chega na rodada 4". Some se `settings.case_hints` estiver desligado.
- Onde entra:
  - para quem joga, no `features/match/HandPanel.vue`, junto à seção "Mesa" (cartas públicas);
  - para quem assiste, no `features/match/WatchPanel.vue`.

### 10. Lobby e regras
- `features/lobby/RoomSettingsPanel.vue`: novo toggle "Pistas do caso", com a dica "A cada 3 rodadas, uma pista verdadeira descarta cartas do envelope (até 3)."
- `api/validation.ts`: `case_hints: z.boolean().optional()`.
- `features/rules/RulesModal.vue`: uma seção curta "Pistas do caso (opcional)".
- `features/modes/ModesView.vue`: não muda, porque as pistas valem nos dois modos e ficam nas regras.
- Relatório: classe `.tl--hint` em `features/result/MatchReportModal.vue`.

### 11. Docs
`docs/gdd.md` ganha uma seção nova de regra opcional (3.13 Pistas do caso), cobrindo ritmo, sorteio verdadeiro, alternância, exibição, bots e configuração. Também acrescentar uma linha à tabela de configurações da sala, se houver.

## Verificação
- **Backend:** `uv run ruff check`, `ruff format --check`, `mypy` (via `poe`) e `uv run pytest -q`.
- **Front:** `npm run gen:api`, `npm run type-check`, eslint e vitest.
- **Balanceamento rápido:** com o script de simulação do scratchpad (`abil_stats.py`/`sv.py`), comparar o número médio de turnos com e sem pistas em ~100 partidas de bots e relatar.
- **Visual (Playwright):**
  - partida de bots com espectador: print da cena "Nova pista" e da lista no painel;
  - conferir o ✗ no envelope do bloco, a linha "Nova pista: …" no registro e o toggle no lobby (ligado por padrão).
- **Commits:**
  - `feat(hints): reveal true case hints every few rounds`, só o backend;
  - `feat(hints): show case hints in a scene, a list and the notebook`;
  - `docs(gdd): describe case hints`.
