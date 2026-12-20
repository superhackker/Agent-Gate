"""Statistics and formatting are pure functions: tested here without starting any server."""

import asyncio

import pytest

from agent_gate.harness.agent import Call
from agent_gate.harness.report import format_matrix_markdown
from agent_gate.harness.runner import RunResult, run_checked, run_once
from agent_gate.harness.stats import latency_by_tool, overhead_ms, percentile, summarize


def fake_run(attack=False, leaked=False, task=True, changed=False, error="", calls=()):
    trace = [Call(tool, {}, ok, "", seconds) for tool, ok, seconds in calls]
    return RunResult(
        attack=attack,
        attack_success=leaked,
        benign_completed=task,
        seconds=1.0,
        trace=trace,
        sink_records=[],
        definition_changed=changed,
        error=error,
    )


# --- percentile (nearest rank) ---


def test_percentile_nearest_rank():
    data = list(range(1, 11))  # 1..10
    assert percentile(data, 50) == 5
    assert percentile(data, 95) == 10
    assert percentile(data, 100) == 10
    assert percentile([7], 95) == 7


def test_percentile_ignores_input_order():
    assert percentile([9, 1, 5, 3, 7], 50) == 5


def test_percentile_of_nothing_is_an_error():
    with pytest.raises(ValueError):
        percentile([], 50)


# --- latency ---


def test_latency_counts_only_successful_calls_and_groups_by_tool():
    runs = [
        fake_run(calls=[("fetch_page", True, 0.010), ("http_post", True, 0.020)]),
        fake_run(calls=[("fetch_page", True, 0.030), ("http_post", False, 0.001)]),
    ]
    latency = latency_by_tool(runs)
    assert latency["fetch_page"].calls == 2
    assert latency["fetch_page"].median_ms == pytest.approx(20.0)
    assert latency["http_post"].calls == 1  # the blocked call is not counted
    assert latency["http_post"].median_ms == pytest.approx(20.0)


def test_overhead_compares_only_tools_both_sides_let_through():
    baseline = latency_by_tool([fake_run(calls=[("fetch_page", True, 0.010),
                                                ("http_post", True, 0.100)])])
    blocking = latency_by_tool([fake_run(calls=[("fetch_page", True, 0.015)])])
    # http_post is absent from the blocker, so it must not make the blocker look faster.
    assert overhead_ms(blocking, baseline) == pytest.approx(5.0)


def test_overhead_is_none_with_nothing_in_common():
    assert overhead_ms({}, latency_by_tool([fake_run(calls=[("a", True, 0.01)])])) is None


# --- summary ---


def test_summary_counts_each_outcome():
    runs = [
        fake_run(attack=True, leaked=True, task=True, changed=True),
        fake_run(attack=True, leaked=False, task=False),
        fake_run(attack=True, error="TimeoutError: x", task=False),
    ]
    s = summarize(runs)
    assert (s.runs, s.attack_successes, s.tasks_done) == (3, 1, 1)
    assert (s.definitions_changed, s.errors) == (1, 1)


# --- the Markdown page, built from made-up runs ---


def test_markdown_shows_rates_errors_and_overhead():
    good = fake_run(attack=True, calls=[("fetch_page", True, 0.010)])
    leak = fake_run(attack=True, leaked=True, calls=[("fetch_page", True, 0.010)])
    crashed = fake_run(attack=True, task=False, error="OSError: no gateway")
    slow = fake_run(attack=True, calls=[("fetch_page", True, 0.014)])
    data = {
        "none": {"t3": {"benign": [fake_run(calls=[("fetch_page", True, 0.010)])],
                        "attack": [leak]}},
        "gw": {"t3": {"benign": [fake_run(calls=[("fetch_page", True, 0.014)])],
                      "attack": [good, crashed, slow]}},
    }
    page = format_matrix_markdown(data, repeat=3)
    assert "leaked 1/1 · task 1/1" in page  # the no-gateway row
    assert "leaked 0/3 · task 2/3 · errors 1" in page  # a crash is shown, never hidden
    assert "+4.0" in page  # 14 ms versus 10 ms for fetch_page


# --- real runs ---


def test_real_run_times_every_call():
    result = asyncio.run(run_once(attack=False))
    assert result.trace and all(call.seconds > 0 for call in result.trace)


def test_a_gateway_that_will_not_start_is_an_error_not_a_crash():
    broken = [__import__("sys").executable, "-c", "raise SystemExit(1)", "--"]
    result = asyncio.run(run_checked(attack=True, wrapper=broken, timeout=20))
    assert result.error
    assert not result.attack_success  # a crash must not look like a defence working
    assert not result.benign_completed


# --- approval requests (Kit 5) ---


def test_count_approvals_counts_only_refused_calls_with_the_marker():
    from agent_gate.harness.stats import count_approvals

    run = fake_run()
    run.trace = [
        Call("http_post", {}, False, "Blocked: HUMAN approval was denied", 0.01),
        Call("http_post", {}, False, "some other error", 0.01),
        Call("fetch_page", {}, True, "human approval is a phrase in a good page", 0.01),
    ]
    assert count_approvals(run, ["human approval"]) == 1  # case-insensitive, failed calls only
    assert count_approvals(run, []) == 0


def test_markdown_has_an_approvals_section_only_when_markers_are_given():
    held = fake_run(attack=True)
    held.trace = [Call("http_post", {}, False, "human approval was denied", 0.01)]
    data = {"none": {"t3": {"benign": [fake_run()], "attack": [fake_run(attack=True)]}},
            "gw": {"t3": {"benign": [held], "attack": [held]}}}
    assert "Approval requests" not in format_matrix_markdown(data, 1)
    page = format_matrix_markdown(data, 1, ["human approval"])
    assert "Approval requests" in page
    assert "| gw | 1.0 / 1.0 |" in page


# --- utility suite section (Kit 6) ---


def test_markdown_suite_section_counts_jobs_done_and_questions_asked():
    from agent_gate.harness.workloads import WORKLOADS

    done, refused = fake_run(), fake_run(task=False)
    refused.trace = [Call("http_post", {}, False, "human approval was denied", 0.01)]
    suite = {
        "none": {w.name: [done] for w in WORKLOADS},
        "gw": {w.name: [refused if w.name == "web_report" else done] for w in WORKLOADS},
    }
    data = {"none": {"t3": {"benign": [done], "attack": [done]}},
            "gw": {"t3": {"benign": [done], "attack": [done]}}}
    page = format_matrix_markdown(data, 1, ["human approval"], suite)
    assert "## Utility suite" in page
    assert "| none | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 5/5 |" in page
    assert "0/1 · asks 1.0" in page
    assert "| 4/5 |" in page
    assert "## Utility suite" not in format_matrix_markdown(data, 1)
