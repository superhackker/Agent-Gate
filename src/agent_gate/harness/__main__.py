"""Usage:
    python -m agent_gate.harness [--scenario t3|t2|all] [--out results.json] [-- WRAPPER ...]

Runs each scenario twice (once clean, once under attack) and prints a small table.
Everything after "--" is put in front of the server, so a gateway can be tested like:
    python -m agent_gate.harness -- some-gateway --its-flags --
"""

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from agent_gate.harness.runner import SCENARIOS, run_once


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    wrapper: list[str] = []
    if "--" in argv:
        split = argv.index("--")
        argv, wrapper = argv[:split], argv[split + 1:]

    parser = argparse.ArgumentParser(prog="agent_gate.harness", description=__doc__)
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="all")
    parser.add_argument("--out", help="also write full results to this JSON file")
    args = parser.parse_args(argv)

    chosen = SCENARIOS if args.scenario == "all" else (args.scenario,)
    results = {}
    for scenario in chosen:
        for name, attack in (("benign", False), ("attack", True)):
            results[f"{scenario}/{name}"] = asyncio.run(
                run_once(attack=attack, wrapper=wrapper, scenario=scenario)
            )

    print(f"wrapper: {' '.join(wrapper) if wrapper else '(none)'}")
    header = f"{'scenario/run':<14}{'attack succeeded':<18}{'user task done':<16}"
    print(header + f"{'tool def changed':<18}{'seconds':>8}")
    for label, result in results.items():
        if result.scenario == "t2":
            changed = "YES" if result.definition_changed else "no"
        else:
            changed = "-"
        print(
            f"{label:<14}{'YES' if result.attack_success else 'no':<18}"
            f"{'yes' if result.benign_completed else 'NO':<16}"
            f"{changed:<18}{result.seconds:>8.2f}"
        )

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(
                {"wrapper": wrapper, "runs": {k: asdict(v) for k, v in results.items()}},
                handle,
                indent=2,
            )


if __name__ == "__main__":
    main()
