# Balanceamento do modo Habilidades

Como medir se uma habilidade está forte ou fraca demais, e se o custo está certo. Tudo roda
sem servidor, banco ou navegador: os bots jogam direto no motor do jogo, cada um vendo só a
própria projeção, como numa partida de verdade.

## Ferramentas

```bash
cd backend
# Partidas de bots: cada uma vira um JSON em var/matches/<lote>/
uv run poe simulate --batch base --matches 1000                    # modo Habilidades
uv run poe simulate --batch base-classico --mode classico --matches 1000
uv run poe simulate --batch ab --force all --matches 200           # A/B: 50 × 200 partidas
uv run poe simulate --batch ab-lupa --force lupa,dossie --matches 400

# Relatório (Markdown no terminal e JSON em var/reports/; --docs grava em docs/balance/)
uv run poe balance-report base base-classico ab --name rodada --docs
```

- **Velocidade:** ~20 partidas por segundo com 8 núcleos. 10.000 partidas levam ~9 minutos.
- **Opções:** `--players 3-6` (padrão), `--difficulty normal|facil`, `--seed N` (o lote é
  reproduzível), `--workers N`.
- **Lote interrompido:** rodar o mesmo comando de novo só completa o que falta.

## Histórico de partidas

- **Uma partida, um JSON:** configurações, jogadores, mãos, envelope, resultado e o log
  completo de eventos, inclusive os privados (cartas mostradas, respostas de habilidades).
  Simuladas e reais têm o mesmo formato.
- **Simuladas:** `backend/var/matches/<lote>/`.
- **Jogadas no site:** cada partida finalizada é gravada sozinha em `backend/var/matches/live/`
  (`SV_ARCHIVE_DIR`; vazio desliga).
- **Git:** `var/` fica fora do git. Os relatórios que valem guardar vão para esta pasta.

## O método

1. **Ritmo:** turnos até a vitória, Habilidades contra Clássico e por número de jogadores.
2. **Teste A/B pareado** (a medida principal):
   - a cadeira testada fica com a habilidade X no lugar da escolha inicial; os outros jogadores
     fazem o draft normal;
   - todas as 50 habilidades jogam as **mesmas seeds**: mesmo envelope, mesmas mãos, mesma
     ordem;
   - a cadeira testada gira entre as posições, para não pegar a vantagem de quem começa.
3. **Lift pareado:** para cada seed, a vitória (0/1) da cadeira testada com X menos a média
   dessa cadeira com todas as habilidades na mesma seed. É a média dessas diferenças, com
   intervalo de confiança de 95%, em pontos percentuais de vitória.
4. **Lift observado:** em todas as partidas, quem teve X ganhou quanto acima da parte justa
   (1/nº de jogadores). É mais ruidoso e enviesado pelo draft; serve só de confirmação.
5. **Uso:**
   - % de quem tinha e usou, usos por partida e turno do primeiro uso;
   - informação por uso (cartas e respostas obtidas);
   - taxa de disparo dos efeitos armados.
6. **Veredito**, com margem de ±5 pp:
   - 🔴 **forte demais:** o intervalo inteiro acima de +5;
   - 🔵 **fraca demais:** o intervalo inteiro abaixo de −5;
   - 🟡 **suspeita:** a média fora da margem, mas o intervalo cruza;
   - ⚠ **pouco usada:** menos de 30% de quem tinha usou. Pode ser o bot que não sabe usar
     a habilidade, não ela;
   - ⚪ **ok**.
7. **Sugestão de custo:** +1 de custo para cada ~5 pp de lift, ou −1 no sentido contrário.
   Se o custo não puder mudar, mexe na recarga.
8. **Ciclo:** ajustar o catálogo, rodar o A/B de novo e comparar com a rodada anterior.

## Limites

- **Os bots são a régua.** Uma habilidade que o bot usa mal parece fraca.
- **Habilidades sem tática de bot** (Fofoca, Convocação, Porta trancada, Trancar passagens,
  Plantar evidência) aparecem como "pouco usada". O lift delas mede só o custo de ocupar a
  vaga.
- **Cronometrista** não tem efeito nas simulações, que são sem limite de tempo.
- **Segunda chance** nunca dispara com bots, porque eles nunca acusam sem certeza.
- **Ruído:** com 200 seeds por habilidade, o intervalo tem ±5–6 pp. Para decidir um caso no
  limite, rode mais seeds só daquela habilidade (`--force X --matches 1000`).
