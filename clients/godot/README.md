# Cliente Godot (desktop) — futuro

Este cliente ainda não existe. O backend já foi desenhado para ele: toda regra fica no
servidor e a comunicação é HTTP + JSON simples, fácil de consumir com `HTTPRequest` do
Godot 4. Para receber mudanças sem polling há um WebSocket opcional (`WebSocketPeer`), com o
protocolo descrito em `backend/README.md`; o polling abaixo continua válido.

## Contrato

- Especificação completa: [`contracts/openapi.json`](../../contracts/openapi.json).
- Catálogo e tabuleiro (casas, cômodos, portas, saídas): `GET /api/catalog` — desenhe o
  tabuleiro a partir dele, não duplique o layout.
- Posições: `{ "kind": "tile", "x": 7, "y": 3 }` ou `{ "kind": "room", "room": "biblioteca" }`.
  No comando `MoveTo` o caminho usa a forma compacta: `"7,3"` e `"@biblioteca"`.

## Ciclo do cliente

1. `POST /api/matches` (ou `/join`) → guarde `match_id`, `player_id`, `token` (memória/arquivo do usuário).
2. A cada ~1 s: `GET /api/matches/{id}/view?since=<versão local>` com `Authorization: Bearer <token>`.
   - `204` → nada mudou.
   - `200` → `{view, events}`: substitua o estado pela `view`; anime os `events` em ordem
     (fila de animação; a primeira carga não anima).
3. Ações: `POST /api/matches/{id}/commands?since=<versão>` com
   `{"command": {"type": "RollDice"}, "client_seq": n}` (`client_seq` estritamente crescente).
   A resposta já traz a `view` atualizada.
4. Habilite botões **somente** por `view.affordances` (`can_roll`, `reachable`, `can_suggest`,
   `must_show_card`, …). Quando negado, `affordances.reasons` traz o motivo em texto.
5. Prazos vêm como timestamps (segundos epoch). Use `view.server_time` para calcular o offset
   do relógio local.

## Tipos de comando

`PickSuspect`, `SetReady`, `UpdateSettings`, `StartMatch`, `LeaveMatch`, `AddBot`, `RemoveBot`,
`RollDice`, `MoveTo`,
`UseSecretPassage`, `StayInRoom`, `MakeSuggestion`, `ShowCard`, `OpenAccusation`,
`ConfirmAccusation`, `CancelAccusation`, `EndTurn`, `ReturnFromAway`.

Erros: `{ "code": "NOT_YOUR_TURN", "reason": "Não é a sua vez." }` com HTTP 401/404/409/422/429.
