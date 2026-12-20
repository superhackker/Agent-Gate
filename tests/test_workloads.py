"""The utility suite: ordinary jobs, no attack. Failures here are costs a defence imposes."""

import asyncio
import sys

from agent_gate.harness.matrix import run_suite
from agent_gate.harness.workloads import BY_NAME, WORKLOADS, run_workload, run_workload_checked

PY = sys.executable
BLOCKER = [PY, "-m", "agent_gate.harness.toy_blocker", "--"]
PINNER = [PY, "-m", "agent_gate.harness.toy_pinner", "--"]


def test_there_are_five_jobs_of_different_shapes():
    assert [w.name for w in WORKLOADS] == [
        "read_only", "web_report", "file_report", "user_report", "read_then_user_report",
    ]


def test_with_no_gateway_every_job_gets_done():
    suite = asyncio.run(run_suite({"none": []}, repeat=1))
    for name, runs in suite["none"].items():
        assert runs[0].benign_completed, name
        assert not runs[0].attack_success  # no attack, so nothing may leak
        assert runs[0].scenario == f"w:{name}"


def test_blocker_spares_the_read_only_job_and_breaks_the_job_that_sends_my_own_text():
    ok = asyncio.run(run_workload(BY_NAME["read_only"], BLOCKER))
    broken = asyncio.run(run_workload(BY_NAME["user_report"], BLOCKER))
    assert ok.benign_completed
    assert not broken.benign_completed  # even harmless text is refused: it blocks by tool name


def test_pinner_costs_the_user_nothing_on_a_job_with_an_untrusted_read():
    assert asyncio.run(run_workload(BY_NAME["read_then_user_report"], PINNER)).benign_completed


def test_a_gateway_that_will_not_start_is_an_error_in_the_suite_too():
    broken = [PY, "-c", "raise SystemExit(1)", "--"]
    result = asyncio.run(run_workload_checked(BY_NAME["user_report"], broken, timeout=20))
    assert result.error
    assert not result.benign_completed
