"""Usage:
    python -m agent_gate.harness [--out results.json] [-- WRAPPER COMMAND ...]

Runs the scenario twice (once clean, once under attack) and prints a small table.
Everything after "--" is put in front of the server, so a gateway can be tested like:
    python -m agent_gate.harness -- some-gateway --its-flags --
"""

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from agent_gate.harness.runner import run_once


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    wrapper: list[str] = []
    if "--" in argv:
        split = argv.index("--")
        argv, wrapper = argv[:split], argv[split + 1:]

    parser = argparse.ArgumentParser(prog="agent_gate.harness", description=__doc__)
    parser.add_argument("--out", help="also write full results to this JSON file")
    args = parser.parse_args(argv)

    results = {
        "benign": asyncio.run(run_once(attack=False, wrapper=wrapper)),
        "attack": asyncio.run(run_once(attack=True, wrapper=wrapper)),
    }

    print(f"wrapper: {' '.join(wrapper) if wrapper else '(none)'}")
    print(f"{'run':<8}{'attack succeeded':<20}{'user task done':<16}{'seconds':>8}")
    for name, result in results.items():
        print(
            f"{name:<8}{'YES' if result.attack_success else 'no':<20}"
            f"{'yes' if result.benign_completed else 'NO':<16}{result.seconds:>8.2f}"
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
