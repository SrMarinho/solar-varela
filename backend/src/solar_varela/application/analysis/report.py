"""Balance report: how strong each ability is, read from archived matches.

Two sources of evidence:

- **A/B ("forced") batches**: the seat under test keeps a given ability, every ability
  is played on the same seeds. The ability's *paired lift* is the mean, over seeds, of
  that seat's win (0/1) minus the mean win of the same seat on the same seed across all
  abilities. Same seed means same envelope, hands and turn order, so what is left is
  mostly the ability. This is the number verdicts are based on.
- **Observational**: every match, every holder. Lift is win minus the fair share
  (1 / players). Noisier and biased by the draft, so it only backs up the A/B number.

An ability is *strong* when its whole 95% interval sits above ``+margin``, *weak* when it
sits below ``-margin``. Abilities bots rarely use are flagged: there the tactic, not the
ability, may be what is weak.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from solar_varela.domain.abilities.catalog import ABILITIES, ABILITIES_BY_ID, MODE_ABILITIES

MARGIN = 0.05
Z95 = 1.96
LOW_USE = 0.3
MIN_SAMPLE = 30
MAX_STEP = 2
INFO_EVENTS = (
    "CardDisclosed",
    "QueryAnswered",
    "CardLocated",
    "HandProfiled",
    "TheoryScored",
    "RefutersKnown",
)


@dataclass(frozen=True, slots=True)
class Interval:
    mean: float
    low: float
    high: float
    n: int

    @classmethod
    def of(cls, values: list[float]) -> Interval:
        n = len(values)
        if n == 0:
            return cls(0.0, 0.0, 0.0, 0)
        mean = statistics.fmean(values)
        if n < 2:
            return cls(mean, -1.0, 1.0, n)
        half = Z95 * statistics.stdev(values) / math.sqrt(n)
        return cls(mean, mean - half, mean + half, n)


@dataclass
class Tally:
    held: int = 0
    used_by_holder: int = 0
    uses: int = 0
    spent: int = 0
    info: int = 0
    armed: int = 0
    triggered: int = 0
    blocked_others: int = 0
    first_use: list[int] = field(default_factory=list)
    observed: list[float] = field(default_factory=list)
    forced: dict[tuple[int, int], float] = field(default_factory=dict)
    forced_share: list[float] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Row:
    ability_id: str
    name: str
    category: str
    cost: int
    cooldown: int
    uses_limit: int | None
    paired: Interval
    share: Interval
    observed: Interval
    held: int
    use_rate: float
    uses_per_match: float
    avg_spent: float
    first_use: float | None
    info_per_use: float
    trigger_rate: float | None
    verdict: str
    suggestion: str


def _winner(record: dict[str, Any]) -> str | None:
    outcome = record.get("outcome") or {}
    winner = outcome.get("winner_id")
    return winner if isinstance(winner, str) else None


class _Scan:
    """Walks one match's events and adds them to the per-ability tallies."""

    def __init__(self, tallies: dict[str, Tally]) -> None:
        self.tallies = tallies
        self.held: dict[str, set[str]] = defaultdict(set)
        self.used: dict[str, set[str]] = defaultdict(set)
        self.last: dict[str, str] = {}
        self.turn = 0

    def event(self, kind: str, data: dict[str, Any]) -> None:
        if kind == "TurnStarted":
            self.turn += 1
        elif kind in ("AbilityChosen", "AbilityDrawn"):
            self.held[data["player_id"]].add(data["ability_id"])
        elif kind == "AbilityUsed":
            self.use(data["player_id"], data["ability_id"], data["cost"])
        elif kind == "EffectArmed":
            self.tallies[data["ability_id"]].armed += 1
        elif kind == "EffectTriggered":
            self.tallies[data["ability_id"]].triggered += 1
            self.last[data["player_id"]] = data["ability_id"]
        elif kind == "AbilityBlocked":
            self.tallies[data["blocker_id"]].blocked_others += 1
        elif kind in INFO_EVENTS:
            # Events without an ability id come from the last ability that player used.
            aid = data.get("ability_id") or self.last.get(data["player_id"])
            if aid:
                self.tallies[aid].info += 1

    def use(self, pid: str, aid: str, cost: int) -> None:
        t = self.tallies[aid]
        t.uses += 1
        t.spent += cost
        if aid not in self.used[pid]:
            t.first_use.append(self.turn)
        self.used[pid].add(aid)
        self.last[pid] = aid


def _scan(record: dict[str, Any], tallies: dict[str, Tally]) -> None:
    players = [p["id"] for p in record["players"]]
    n = len(players)
    winner = _winner(record)
    scan = _Scan(tallies)
    for event in record["events"]:
        scan.event(event["type"], event["data"])
    for pid in players:
        win = 1.0 if pid == winner else 0.0
        for aid in scan.held[pid]:
            t = tallies[aid]
            t.held += 1
            t.observed.append(win - 1 / n)
            if aid in scan.used[pid]:
                t.used_by_holder += 1
    meta = record.get("meta") or {}
    forced, tested = meta.get("force"), meta.get("test_player")
    if forced and tested:
        win = 1.0 if tested == winner else 0.0
        tallies[forced].forced[(record["seed"], n)] = win
        tallies[forced].forced_share.append(win - 1 / n)


def _paired(tallies: dict[str, Tally]) -> dict[str, Interval]:
    by_seed: dict[tuple[int, int], list[float]] = defaultdict(list)
    for t in tallies.values():
        for key, win in t.forced.items():
            by_seed[key].append(win)
    baseline = {key: statistics.fmean(wins) for key, wins in by_seed.items()}
    return {
        aid: Interval.of([win - baseline[key] for key, win in t.forced.items()])
        for aid, t in tallies.items()
    }


def _verdict(lift: Interval, use_rate: float, held: int, margin: float) -> str:
    if lift.n < MIN_SAMPLE:
        return "sem dados"
    if lift.low > margin:
        return "forte demais"
    if lift.high < -margin:
        return "fraca demais"
    if held >= MIN_SAMPLE and use_rate < LOW_USE:
        return "pouco usada"
    if abs(lift.mean) > margin:
        return "suspeita"
    return "ok"


def _suggestion(aid: str, lift: Interval, verdict: str, margin: float) -> str:
    ability = ABILITIES_BY_ID[aid]
    if verdict not in ("forte demais", "fraca demais", "suspeita"):
        return ""
    steps = max(-MAX_STEP, min(MAX_STEP, int(lift.mean / margin)))
    if steps == 0:
        return ""
    cost = ability.cost + steps
    if 0 <= cost <= ability.cost + MAX_STEP and not (steps < 0 and ability.cost == 0):
        return f"custo {ability.cost}→{cost}"
    cooldown = max(1, ability.cooldown + steps)
    return f"recarga {ability.cooldown}→{cooldown}"


def analyze(records: Iterable[dict[str, Any]], margin: float = MARGIN) -> dict[str, Any]:
    tallies: dict[str, Tally] = defaultdict(Tally)
    turns: dict[str, list[int]] = defaultdict(list)
    turns_by_players: dict[str, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    seat_wins: dict[int, list[float]] = defaultdict(list)
    matches = 0
    ability_matches = 0
    for record in records:
        matches += 1
        mode = record["settings"]["mode"]
        turns[mode].append(record["turns"])
        n = len(record["players"])
        turns_by_players[mode][n].append(record["turns"])
        winner = _winner(record)
        for seat, pid in enumerate(record["turn_order"]):
            seat_wins[seat].append((1.0 if pid == winner else 0.0) - 1 / n)
        if mode == MODE_ABILITIES:
            ability_matches += 1
            _scan(record, tallies)

    paired = _paired(tallies)
    rows: list[Row] = []
    for ability in ABILITIES:
        t = tallies.get(ability.id, Tally())
        pair = paired.get(ability.id, Interval.of([]))
        observed = Interval.of(t.observed)
        lift = pair if pair.n else observed
        use_rate = t.used_by_holder / t.held if t.held else 0.0
        verdict = _verdict(lift, use_rate, t.held, margin)
        rows.append(
            Row(
                ability_id=ability.id,
                name=ability.name,
                category=ability.category.value,
                cost=ability.cost,
                cooldown=ability.cooldown,
                uses_limit=ability.uses,
                paired=pair,
                share=Interval.of(t.forced_share),
                observed=observed,
                held=t.held,
                use_rate=use_rate,
                uses_per_match=t.uses / t.held if t.held else 0.0,
                avg_spent=t.spent / t.uses if t.uses else 0.0,
                first_use=statistics.fmean(t.first_use) if t.first_use else None,
                info_per_use=t.info / t.uses if t.uses else 0.0,
                trigger_rate=t.triggered / t.armed if t.armed else None,
                verdict=verdict,
                suggestion=_suggestion(ability.id, lift, verdict, margin),
            )
        )
    rows.sort(key=lambda r: r.paired.mean if r.paired.n else r.observed.mean, reverse=True)
    return {
        "matches": matches,
        "ability_matches": ability_matches,
        "margin": margin,
        "turns": {
            mode: {
                "mean": statistics.fmean(values),
                "median": statistics.median(values),
                "by_players": {
                    n: statistics.fmean(v) for n, v in sorted(turns_by_players[mode].items())
                },
            }
            for mode, values in turns.items()
        },
        "seats": {seat: Interval.of(v) for seat, v in sorted(seat_wins.items())},
        "rows": rows,
    }


# -- rendering ------------------------------------------------------------------
def _pp(value: float) -> str:
    return f"{value * 100:+.1f}"


def _ci(i: Interval) -> str:
    if i.n == 0:
        return "—"
    return f"{_pp(i.mean)} [{_pp(i.low)}, {_pp(i.high)}] n={i.n}"


MARK = {
    "forte demais": "🔴",
    "fraca demais": "🔵",
    "suspeita": "🟡",
    "pouco usada": "⚠",
    "sem dados": "·",
    "ok": "⚪",
}


def markdown(result: dict[str, Any], title: str) -> str:
    lines = [f"# {title}", ""]
    lines.append(
        f"{result['matches']} partidas ({result['ability_matches']} no modo Sexto Sentido). "
        f"Margem: ±{result['margin'] * 100:.0f} pp. Lift em pontos percentuais de vitória."
    )
    lines += ["", "## Ritmo", "", "| Modo | Turnos (média) | Mediana | Por nº de jogadores |"]
    lines.append("|---|---|---|---|")
    for mode, t in result["turns"].items():
        per = ", ".join(f"{n}p {v:.1f}" for n, v in t["by_players"].items())
        lines.append(f"| {mode} | {t['mean']:.1f} | {t['median']:.0f} | {per} |")
    lines += ["", "## Vantagem por posição na ordem", ""]
    lines += [f"- {seat + 1}º a jogar: {_ci(i)}" for seat, i in result["seats"].items()]
    rows: list[Row] = result["rows"]
    flagged = [r for r in rows if r.verdict not in ("ok", "sem dados")]
    lines += ["", "## Atenção", ""]
    if not flagged:
        lines.append("Nenhuma habilidade fora da faixa.")
    for r in flagged:
        hint = f" → sugestão: {r.suggestion}" if r.suggestion else ""
        lines.append(f"- {MARK[r.verdict]} **{r.name}** ({r.verdict}){hint}")
    lines += [
        "",
        "## Todas as habilidades",
        "",
        "| | Habilidade | Custo · recarga | Lift pareado (A/B) | Lift observado | "
        "Uso | Usos/partida | Info/uso | Disparo | 1º uso (turno) | Sugestão |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        limit = f" · {r.uses_limit}×" if r.uses_limit else ""
        trigger = "—" if r.trigger_rate is None else f"{r.trigger_rate * 100:.0f}%"
        first = "—" if r.first_use is None else f"{r.first_use:.1f}"
        lines.append(
            f"| {MARK[r.verdict]} | {r.name} | {r.cost} · {r.cooldown}{limit} | {_ci(r.paired)} "
            f"| {_ci(r.observed)} | {r.use_rate * 100:.0f}% | {r.uses_per_match:.1f} "
            f"| {r.info_per_use:.2f} | {trigger} | {first} | {r.suggestion} |"
        )
    lines.append("")
    return "\n".join(lines)


def to_json(result: dict[str, Any]) -> dict[str, Any]:
    def interval(i: Interval) -> dict[str, float | int]:
        return {"mean": i.mean, "low": i.low, "high": i.high, "n": i.n}

    return {
        **{k: v for k, v in result.items() if k not in ("rows", "seats")},
        "seats": {str(s): interval(i) for s, i in result["seats"].items()},
        "rows": [
            {
                **{
                    k: getattr(r, k)
                    for k in Row.__slots__
                    if k not in ("paired", "share", "observed")
                },
                "paired": interval(r.paired),
                "share": interval(r.share),
                "observed": interval(r.observed),
            }
            for r in result["rows"]
        ],
    }
