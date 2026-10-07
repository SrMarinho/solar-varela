# Solar Varela — cliente web

Vue 3 + TypeScript + Vite. O cliente **só renderiza** a projeção recebida do servidor.

| Lib | Uso |
|---|---|
| PixiJS v8 + pixi-viewport + pixi-filters | Tabuleiro WebGL (zoom/pan/pinch, glow nas casas alcançáveis), chuva do menu |
| GSAP | Fila de animação: peões casa a casa, peças convocadas, dados, virada de carta, revelação |
| `src/sync` (próprio) | Transportes plugáveis: WebSocket com reconexão + fallback para polling 1 s (`VITE_SYNC_TRANSPORT`) |
| Pinia + @vueuse/core | Stores (sessão, partida, animação, bloco, preferências) e utilitários |
| Reka UI | Dialog/Tabs/Tooltip acessíveis, estilizados com os tokens |
| openapi-typescript + openapi-fetch + Zod | Cliente tipado do `contracts/openapi.json` + validação em runtime |
| Vitest / Playwright | Unidade / E2E com 3 jogadores reais |

## Estrutura

```
src/
  api/            cliente HTTP tipado, tipos gerados, validação Zod
  board/          renderer Pixi isolado do Vue + GameBoard.vue
  design-system/  componentes base (botão, carta, modal, timer, dados, avatar…)
  domain/         lógica de cliente pura (auto-marcação do bloco)
  features/       menu, lobby, partida, tutorial, palpite, refutação, acusação, resultado, regras
  stores/         Pinia
  styles/         tokens.css (tema escuro/claro) e base
```

## Scripts

```bash
pnpm dev             # :5173 com proxy /api -> :8000
pnpm gen:api         # regenera src/api/schema.d.ts a partir de ../../contracts/openapi.json
pnpm assets:import   # importa a arte (ASSETS_SRC=pasta do pacote) para public/assets em webp
pnpm test            # vitest
pnpm type-check
pnpm lint
pnpm e2e             # playwright (backend rodando em :8000)
pnpm build           # build de produção com CSP estrita
```
