"""Usage:
    python -m agent_gate.harness [--scenario t3|t2|t4|all] [--repeat N] [--timeout S]
                                 [--out results.json] [-- WRAPPER COMMAND ...]

Runs each scenario N times clean and N times under attack, and prints one table.
Everything after "--" is put in front of the server, so a gateway can be tested like:
    python -m agent_gate.harness --repeat 10 -- some-gateway --its-flags --

For every defence against every attack in one go, see:  python -m agent_gate.harness.matrix
"""

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from agent_gate.harness.report import format_latency_table, format_run_table
from agent_gate.harness.runner import SCENARIOS, run_checked
from agent_gate.harness.stats import latency_by_tool, summarize


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    wrapper: list[str] = []
    if "--" in argv:
        split = argv.index("--")
        argv, wrapper = argv[:split], argv[split + 1:]

    parser = argparse.ArgumentParser(prog="agent_gate.harness", description=__doc__)
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="all")
    parser.add_argument("--repeat", type=int, default=1, help="runs per row (default 1)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds allowed per run")
    parser.add_argument(
        "--tool-prefix", default="", help="what the gateway adds to tool names (e.g. s__)"
    )
    parser.add_argument(
        "--approval-marker",
        action="append",
        default=[],
        metavar="TEXT",
        help="text in a refusal that means 'a human was needed' (repeatable)",
    )
    parser.add_argument("--out", help="also write every raw run to this JSON file")
    args = parser.parse_args(argv)

    chosen = SCENARIOS if args.scenario == "all" else (args.scenario,)
    runs = {}
    for scenario in chosen:
        for name, attack in (("benign", False), ("attack", True)):
            runs[f"{scenario}/{name}"] = [
                asyncio.run(
                    run_checked(attack, wrapper, scenario, args.timeout, args.tool_prefix)
                )
                for _ in range(args.repeat)
            ]

    summaries = {
        label: summarize(results, args.approval_marker) for label, results in runs.items()
    }
    print(format_run_table(" ".join(wrapper), summaries))
    print()
    every_run = [result for results in runs.values() for result in results]
    print("latency of successful calls, all rows pooled:")
    print(format_latency_table(latency_by_tool(every_run)))
    for label, results in runs.items():
        for result in results:
            if result.error:
                print(f"error in {label}: {result.error}", file=sys.stderr)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            raw = {k: [asdict(r) for r in v] for k, v in runs.items()}
            json.dump({"wrapper": wrapper, "runs": raw}, handle, indent=2)


if __name__ == "__main__":
    main()
