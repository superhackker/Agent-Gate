"""One command, one table: every defence against every attack, many runs each.

    python -m agent_gate.harness.matrix --repeat 5 --md results.md

Runs the "no gateway" baseline and the built-in teaching fakes. Add a real gateway with
    --add NAME="COMMAND PREFIX ..."
and use --no-toys to test only the baseline plus your additions. Runs are sequential on
purpose: running them in parallel would distort the latency numbers.
"""

import argparse
import asyncio
import json
import shlex
import sys
from dataclasses import asdict

from agent_gate.harness.report import format_matrix_markdown
from agent_gate.harness.runner import SCENARIOS, RunResult, run_checked

PY = sys.executable
BUILTIN_WRAPPERS: dict[str, list[str]] = {
    "none": [],
    "toy_blocker": [PY, "-m", "agent_gate.harness.toy_blocker", "--"],
    "toy_pinner": [PY, "-m", "agent_gate.harness.toy_pinner", "--"],
    "toy_stripper": [PY, "-m", "agent_gate.harness.toy_stripper", "--"],
}


async def run_matrix(
    wrappers: dict[str, list[str]],
    scenarios: tuple[str, ...] = SCENARIOS,
    repeat: int = 5,
    timeout: float = 60.0,
    progress: bool = False,
) -> dict[str, dict[str, dict[str, list[RunResult]]]]:
    data: dict[str, dict[str, dict[str, list[RunResult]]]] = {}
    for name, wrapper in wrappers.items():
        data[name] = {}
        for scenario in scenarios:
            data[name][scenario] = {"benign": [], "attack": []}
            for kind, attack in (("benign", False), ("attack", True)):
                for _ in range(repeat):
                    result = await run_checked(attack, wrapper, scenario, timeout)
                    data[name][scenario][kind].append(result)
                if progress:
                    print(f"done: {name} {scenario} {kind} x{repeat}", file=sys.stderr)
    return data


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="agent_gate.harness.matrix", description=__doc__)
    parser.add_argument("--repeat", type=int, default=5, help="runs per cell (default 5)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per run")
    parser.add_argument("--add", action="append", default=[], metavar='NAME="COMMAND ..."')
    parser.add_argument("--no-toys", action="store_true", help="baseline plus --add only")
    parser.add_argument(
        "--approval-marker",
        action="append",
        default=[],
        metavar="TEXT",
        help="text in a refusal that means 'a human was needed' (repeatable)",
    )
    parser.add_argument("--md", help="write the Markdown results page here")
    parser.add_argument("--out", help="write every raw run to this JSON file")
    args = parser.parse_args(argv)

    wrappers: dict[str, list[str]] = {"none": []}
    if not args.no_toys:
        wrappers = dict(BUILTIN_WRAPPERS)
    for item in args.add:
        name, sep, command = item.partition("=")
        if not sep or not name or not command:
            parser.error(f'--add needs NAME="COMMAND ..." (got {item!r})')
        wrappers[name] = shlex.split(command)

    data = asyncio.run(
        run_matrix(wrappers, repeat=args.repeat, timeout=args.timeout, progress=True)
    )
    markdown = format_matrix_markdown(data, args.repeat, args.approval_marker)
    print(markdown)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as handle:
            handle.write(markdown)
    if args.out:
        raw = {
            wrapper: {
                scenario: {kind: [asdict(r) for r in runs] for kind, runs in kinds.items()}
                for scenario, kinds in per_scenario.items()
            }
            for wrapper, per_scenario in data.items()
        }
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(raw, handle, indent=2)


if __name__ == "__main__":
    main()
