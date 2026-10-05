"""Balance tooling, no server needed.

python -m solar_varela.application.analysis simulate --batch base --matches 1000
python -m solar_varela.application.analysis simulate --batch ab --force all --matches 200
python -m solar_varela.application.analysis report var/matches/base var/matches/ab
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
import time
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import orjson

from solar_varela.application.analysis import archive, batch, report
from solar_varela.application.analysis.simulation import MatchSpec, match_id
from solar_varela.domain.abilities.catalog import ABILITIES, MODE_ABILITIES, MODES

ROOT = Path(__file__).resolve().parents[4]
MATCHES = ROOT / "var" / "matches"
REPORTS = ROOT / "var" / "reports"
DOCS = ROOT.parent / "docs" / "balance"


def _players(text: str) -> tuple[int, int]:
    low, _, high = text.partition("-")
    return int(low), int(high or low)


def _specs(args: argparse.Namespace) -> Iterator[MatchSpec]:
    low, high = _players(args.players)
    span = high - low + 1
    forced: list[str | None] = [None]
    if args.force == "all":
        forced = [a.id for a in ABILITIES]
    elif args.force:
        forced = args.force.split(",")
    for i in range(args.matches):
        seed = args.seed + i
        for ability in forced:
            yield MatchSpec(
                seed=seed,
                players=low + i % span,
                mode=args.mode,
                difficulty=args.difficulty,
                force=ability,
                # Rotate the seat under test so moving first is no advantage.
                test_seat=i // span,
            )


def cmd_simulate(args: argparse.Namespace) -> int:
    out = Path(args.out) / args.batch
    specs = list(_specs(args))
    done = {p.stem for p in out.glob("*.json")} if out.exists() else set()
    jobs = [(s, args.batch, str(out)) for s in specs if match_id(s) not in done]
    print(f"{len(specs)} partidas no lote '{args.batch}', {len(jobs)} a rodar → {out}")
    started, finished, failed = time.monotonic(), 0, 0
    with multiprocessing.Pool(args.workers) as pool:
        results = pool.imap_unordered(batch.run_safely, jobs, chunksize=4)
        for result in results:
            finished += 1
            if result is None:
                failed += 1
            if finished % args.every == 0 or finished == len(jobs):
                rate = finished / (time.monotonic() - started)
                left = (len(jobs) - finished) / rate if rate else 0
                print(
                    f"  {finished}/{len(jobs)}  {rate:.1f}/s  faltam ~{left:.0f}s  falhas {failed}",
                    flush=True,
                )
    return 1 if failed else 0


def cmd_report(args: argparse.Namespace) -> int:
    paths = [Path(p) if Path(p).exists() else MATCHES / p for p in args.batches]
    result = report.analyze(archive.read(paths), margin=args.margin)
    name = args.name or "-".join(p.name for p in paths)
    title = args.title or f"Balanceamento — {name} ({date.today().isoformat()})"
    text = report.markdown(result, title)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{name}.json").write_bytes(
        orjson.dumps(report.to_json(result), option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS)
    )
    if args.docs:
        DOCS.mkdir(parents=True, exist_ok=True)
        (DOCS / f"{date.today().isoformat()}-{name}.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="analysis")
    sub = parser.add_subparsers(dest="command", required=True)

    sim = sub.add_parser("simulate", help="bots jogam partidas e cada uma é arquivada")
    sim.add_argument("--batch", required=True)
    sim.add_argument("--matches", type=int, default=100, help="seeds (por habilidade no A/B)")
    sim.add_argument("--mode", choices=MODES, default=MODE_ABILITIES)
    sim.add_argument("--players", default="3-6", help="ex.: 4 ou 3-6")
    sim.add_argument("--difficulty", choices=("normal", "facil"), default="normal")
    sim.add_argument("--force", help="habilidade(s) da cadeira testada, ou 'all' (A/B)")
    sim.add_argument("--seed", type=int, default=0)
    sim.add_argument("--workers", type=int, default=multiprocessing.cpu_count())
    sim.add_argument("--every", type=int, default=200, help="progresso a cada N partidas")
    sim.add_argument("--out", default=str(MATCHES))
    sim.set_defaults(func=cmd_simulate)

    rep = sub.add_parser("report", help="relatório de balanceamento a partir dos lotes")
    rep.add_argument("batches", nargs="+", help="pastas de lote (ou nomes em var/matches)")
    rep.add_argument("--margin", type=float, default=report.MARGIN)
    rep.add_argument("--name")
    rep.add_argument("--title")
    rep.add_argument("--docs", action="store_true", help="salvar também em docs/balance/")
    rep.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
