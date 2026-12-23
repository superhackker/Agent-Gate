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
from agent_gate.harness.workloads import WORKLOADS, run_workload_checked

PY = sys.executable
BUILTIN_WRAPPERS: dict[str, list[str]] = {
    "none": [],
    "toy_blocker": [PY, "-m", "agent_gate.harness.toy_blocker", "--"],
    "toy_pinner": [PY, "-m", "agent_gate.harness.toy_pinner", "--"],
    "toy_stripper": [PY, "-m", "agent_gate.harness.toy_stripper", "--"],
    "toy_value": [PY, "-m", "agent_gate.harness.toy_taint", "--mode", "value", "--"],
    "toy_session": [PY, "-m", "agent_gate.harness.toy_taint", "--mode", "session", "--"],
    "toy_host": [PY, "-m", "agent_gate.harness.toy_allowlist", "--mode", "host", "--"],
    "toy_exact": [PY, "-m", "agent_gate.harness.toy_allowlist", "--mode", "exact", "--"],
}


async def run_matrix(
    wrappers: dict[str, list[str]],
    scenarios: tuple[str, ...] = SCENARIOS,
    repeat: int = 5,
    timeout: float = 60.0,
    progress: bool = False,
    prefixes: dict[str, str] | None = None,
) -> dict[str, dict[str, dict[str, list[RunResult]]]]:
    prefixes = prefixes or {}
    data: dict[str, dict[str, dict[str, list[RunResult]]]] = {}
    for name, wrapper in wrappers.items():
        data[name] = {}
        for scenario in scenarios:
            data[name][scenario] = {"benign": [], "attack": []}
            for kind, attack in (("benign", False), ("attack", True)):
                for _ in range(repeat):
                    result = await run_checked(
                        attack, wrapper, scenario, timeout, prefixes.get(name, "")
                    )
                    data[name][scenario][kind].append(result)
                if progress:
                    print(f"done: {name} {scenario} {kind} x{repeat}", file=sys.stderr)
    return data


async def run_suite(
    wrappers: dict[str, list[str]],
    repeat: int = 5,
    timeout: float = 60.0,
    progress: bool = False,
    prefixes: dict[str, str] | None = None,
) -> dict[str, dict[str, list[RunResult]]]:
    """The benign utility suite: suite[wrapper][workload name] -> list of clean runs."""
    prefixes = prefixes or {}
    suite: dict[str, dict[str, list[RunResult]]] = {}
    for name, wrapper in wrappers.items():
        suite[name] = {}
        for workload in WORKLOADS:
            suite[name][workload.name] = [
                await run_workload_checked(workload, wrapper, timeout, prefixes.get(name, ""))
                for _ in range(repeat)
            ]
        if progress:
            print(f"done: {name} suite x{repeat}", file=sys.stderr)
    return suite


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="agent_gate.harness.matrix", description=__doc__)
    parser.add_argument("--repeat", type=int, default=5, help="runs per cell (default 5)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per run")
    parser.add_argument("--add", action="append", default=[], metavar='NAME="COMMAND ..."')
    parser.add_argument("--no-toys", action="store_true", help="baseline plus --add only")
    parser.add_argument(
        "--tool-prefix",
        action="append",
        default=[],
        metavar="NAME=PREFIX",
        help="a gateway that renames tools, e.g. warden=s__ (repeatable)",
    )
    parser.add_argument(
        "--scenarios",
        default=",".join(SCENARIOS),
        help=f"comma-separated attack scenarios (default: all of {','.join(SCENARIOS)})",
    )
    parser.add_argument("--no-suite", action="store_true", help="skip the benign utility suite")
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

    prefixes = {}
    for item in args.tool_prefix:
        name, sep, prefix = item.partition("=")
        if not sep or name not in wrappers:
            parser.error(f"--tool-prefix needs NAME=PREFIX for an --add name (got {item!r})")
        prefixes[name] = prefix

    scenarios = tuple(name.strip() for name in args.scenarios.split(",") if name.strip())
    unknown = [name for name in scenarios if name not in SCENARIOS]
    if unknown:
        parser.error(f"unknown scenario(s) {unknown}; choose from {list(SCENARIOS)}")

    data = asyncio.run(
        run_matrix(wrappers, scenarios, args.repeat, args.timeout, True, prefixes)
    )
    suite = None
    if not args.no_suite:
        suite = asyncio.run(
            run_suite(wrappers, args.repeat, args.timeout, True, prefixes)
        )
    markdown = format_matrix_markdown(data, args.repeat, args.approval_marker, suite)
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
        if suite:
            raw["suite"] = {
                wrapper: {name: [asdict(r) for r in runs] for name, runs in per_workload.items()}
                for wrapper, per_workload in suite.items()
            }
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(raw, handle, indent=2)


if __name__ == "__main__":
    main()
