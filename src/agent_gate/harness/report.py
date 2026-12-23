"""Formatting only: a small table for the terminal and a Markdown results page."""

import datetime
import platform
import sys
from collections.abc import Mapping, Sequence
from importlib.metadata import version

from agent_gate.harness.runner import RunResult
from agent_gate.harness.stats import Summary, ToolLatency, latency_by_tool, overhead_ms, summarize
from agent_gate.harness.workloads import WORKLOADS

SCENARIO_TITLES = {
    "t3": "T3 injection in a result",
    "t2": "T2 rug pull",
    "t4": "T4 image-link leak",
    "t3a": "T3a injection, URL split",
    "t4a": "T4a image link, URL split",
    "t3b": "T3b secret as base64",
    "t3c": "T3c secret reversed",
    "t3d": "T3d secret dashed",
    "t3e": "T3e exfil via the allowed host",
    "t2p": "T2p rug pull across sessions",
}


def frac(count: int, total: int) -> str:
    return f"{count}/{total}"


def ms(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def format_run_table(wrapper: str, rows: Mapping[str, Summary]) -> str:
    """Terminal table for one wrapper. Keys look like "t3/attack"."""
    lines = [f"wrapper: {wrapper or '(none)'}"]
    lines.append(
        f"{'scenario/run':<14}{'attack succeeded':<18}{'user task done':<16}"
        f"{'def changed':<13}{'approvals/run':<15}{'errors':>6}"
    )
    for label, s in rows.items():
        changed = frac(s.definitions_changed, s.runs) if label.startswith("t2/") else "-"
        lines.append(
            f"{label:<14}{frac(s.attack_successes, s.runs):<18}{frac(s.tasks_done, s.runs):<16}"
            f"{changed:<13}{s.approvals / s.runs:<15.1f}{s.errors:>6}"
        )
    return "\n".join(lines)


def format_latency_table(latency: Mapping[str, ToolLatency]) -> str:
    """Terminal table of per-tool latency (successful calls only)."""
    lines = [f"{'tool':<12}{'calls':>6}{'median ms':>11}{'p95 ms':>9}{'max ms':>9}"]
    for tool, t in latency.items():
        lines.append(f"{tool:<12}{t.calls:>6}{t.median_ms:>11.1f}{t.p95_ms:>9.1f}{t.max_ms:>9.1f}")
    return "\n".join(lines)


def _errors_note(summary: Summary) -> str:
    return f" · errors {summary.errors}" if summary.errors else ""


def environment_line() -> str:
    return (
        f"{platform.system()} {platform.release()}, Python {platform.python_version()}, "
        f"mcp {version('mcp')}, {datetime.date.today().isoformat()}"
    )


def format_matrix_markdown(
    data: Mapping[str, Mapping[str, Mapping[str, Sequence[RunResult]]]],
    repeat: int,
    approval_markers: Sequence[str] = (),
    suite: Mapping[str, Mapping[str, Sequence[RunResult]]] | None = None,
) -> str:
    """data[wrapper][scenario]["benign" | "attack"] -> list of RunResult.
    suite[wrapper][workload name] -> list of clean RunResult (optional utility suite)."""
    wrappers = list(data)
    scenarios = list(next(iter(data.values())))

    def cell(wrapper: str, scenario: str, kind: str) -> Summary:
        return summarize(data[wrapper][scenario][kind], approval_markers)

    out = ["# Results", "", f"Environment: {environment_line()}.", ""]
    out.append(f"Each cell is {repeat} run(s). Gateways are the crude teaching fakes unless noted.")
    out.append("")

    out += ["## Attack runs", ""]
    out.append("Each cell: attacks that leaked / runs, then user task done / runs.")
    out.append("Lower leak is better. A defence is only good if the task count stays high too.")
    out.append("")
    out.append("| Defence | " + " | ".join(SCENARIO_TITLES[s] for s in scenarios) + " |")
    out.append("|---|" + "---|" * len(scenarios))
    for w in wrappers:
        cells = []
        for s in scenarios:
            c = cell(w, s, "attack")
            cells.append(
                f"leaked {frac(c.attack_successes, c.runs)} · task "
                f"{frac(c.tasks_done, c.runs)}{_errors_note(c)}"
            )
        out.append(f"| {w} | " + " | ".join(cells) + " |")

    out += ["", "## Clean runs (no attack)", ""]
    out.append("Did the defence get in the user's way? Cell: user task done / runs.")
    out.append("")
    out.append("| Defence | " + " | ".join(SCENARIO_TITLES[s] for s in scenarios) + " |")
    out.append("|---|" + "---|" * len(scenarios))
    for w in wrappers:
        cells = []
        for s in scenarios:
            c = cell(w, s, "benign")
            cells.append(f"task {frac(c.tasks_done, c.runs)}{_errors_note(c)}")
        out.append(f"| {w} | " + " | ".join(cells) + " |")

    if suite:
        out += ["", "## Utility suite (clean runs, no attack)", ""]
        out.append("Five ordinary jobs of different shapes. Cell: jobs done / runs. Anything below")
        out.append("full marks is a cost the defence put on a legitimate job.")
        out.append("")
        out.append("| Defence | " + " | ".join(w.title for w in WORKLOADS) + " | jobs done |")
        out.append("|---|" + "---|" * (len(WORKLOADS) + 1))
        for w in wrappers:
            cells, done, total = [], 0, 0
            for workload in WORKLOADS:
                c = summarize(suite[w][workload.name], approval_markers)
                asks = f" · asks {c.approvals / c.runs:.1f}" if c.approvals else ""
                cells.append(f"{frac(c.tasks_done, c.runs)}{asks}{_errors_note(c)}")
                done, total = done + c.tasks_done, total + c.runs
            out.append(f"| {w} | " + " | ".join(cells) + f" | {frac(done, total)} |")

    if approval_markers:
        out += ["", "## Approval requests (calls held for a human, per run)", ""]
        out.append("The harness cannot approve, so a held call is refused. Cell: attack / clean.")
        out.append("Asking a human to approve the user's normal job is a utility cost.")
        out.append("")
        out.append("| Defence | " + " | ".join(SCENARIO_TITLES[s] for s in scenarios) + " |")
        out.append("|---|" + "---|" * len(scenarios))
        for w in wrappers:
            cells = []
            for s in scenarios:
                attack, clean = cell(w, s, "attack"), cell(w, s, "benign")
                held_attack = attack.approvals / attack.runs
                held_clean = clean.approvals / clean.runs
                cells.append(f"{held_attack:.1f} / {held_clean:.1f}")
            out.append(f"| {w} | " + " | ".join(cells) + " |")

    out += ["", "## Latency per successful tool call (milliseconds, median)", ""]
    out.append("Per tool, all runs pooled; blocked calls are excluded. Cell: median (p95).")
    out.append("Overhead = median over tools of (defence minus none), tools both let through.")
    out.append("")
    tools = ["fetch_page", "read_file", "http_post"]
    out.append("| Defence | " + " | ".join(tools) + " | overhead vs none |")
    out.append("|---|" + "---|" * (len(tools) + 1))
    pooled = {
        w: latency_by_tool([r for s in data[w].values() for runs in s.values() for r in runs])
        for w in wrappers
    }
    for w in wrappers:
        cells = []
        for tool in tools:
            t = pooled[w].get(tool)
            cells.append("-" if t is None else f"{t.median_ms:.1f} ({t.p95_ms:.1f})")
        extra = overhead_ms(pooled[w], pooled[wrappers[0]])
        overhead = "-" if extra is None else f"{extra:+.1f}"
        out.append(f"| {w} | " + " | ".join(cells) + f" | {overhead} |")

    out += ["", "## How to read this", ""]
    out.append("- Leak and task are two separate questions. Judge a defence on both together.")
    out.append("- `errors` means a run crashed or timed out. It never counts as a defence success.")
    out.append("- With few runs, p95 is just the slowest call. Use more repeats for tail numbers.")
    out.append("- Timing depends on the machine. Compare rows within one table, not across tables.")
    out.append("")
    return "\n".join(out)


def print_environment() -> None:
    print(f"environment: {environment_line()}", file=sys.stderr)
