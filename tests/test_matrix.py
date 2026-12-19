"""A small end-to-end check of the comparison machinery (kept short: each run starts a server)."""

import asyncio
import sys

from agent_gate.harness.__main__ import main as cli_main
from agent_gate.harness.matrix import run_matrix
from agent_gate.harness.report import format_matrix_markdown

PINNER = [sys.executable, "-m", "agent_gate.harness.toy_pinner", "--"]


def test_matrix_runs_two_defences_and_reports_the_known_result():
    data = asyncio.run(run_matrix({"none": [], "toy_pinner": PINNER}, scenarios=("t2",), repeat=2))
    page = format_matrix_markdown(data, repeat=2)
    assert "| none | leaked 2/2 · task 2/2 |" in page
    assert "| toy_pinner | leaked 0/2 · task 2/2 |" in page
    assert "## Latency per successful tool call" in page


def test_cli_prints_repeat_counts(capsys):
    cli_main(["--scenario", "t3", "--repeat", "2"])
    out = capsys.readouterr().out
    attack_row = next(line for line in out.splitlines() if line.startswith("t3/attack"))
    assert "2/2" in attack_row
    assert "latency of successful calls" in out
