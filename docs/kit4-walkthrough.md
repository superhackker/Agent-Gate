# Kit 4 walkthrough: repeats, timing and the results table

After this document you should be able to say what each number in the results table means,
and why the table is built the way it is.

## 1. Why this kit exists

One run proves very little. To compare gateways you need rates (how many of N runs), honest
timing, and a way to record a gateway that crashes without hiding it. This kit adds all
three, and one command that produces the full defence-by-attack table.

## 2. How to use it

```bash
# one gateway, many runs
python -m agent_gate.harness --repeat 10 -- <gateway command> --

# everything at once: baseline plus the four teaching fakes, written to a page
python -m agent_gate.harness.matrix --repeat 5 --md results.md

# a real gateway later, next to the baseline only
python -m agent_gate.harness.matrix --no-toys --add mygate="some-gateway --flags --"
```

The wrapper rule is the same as before: the harness puts your command in front of the
server command. If a gateway expects a `--` before the server command, make it the last
word of your wrapper.

Runtime is about 1.2 seconds per run, so the full matrix takes roughly 30 seconds per
repeat. `--repeat 5` is about 2.5 minutes.

## 3. Design decisions, and why

**Rates, not yes or no.** Every cell is "k of N". A defence that works 4 times out of 5 is a
different thing from one that always works.

**Errors are counted separately.** If a gateway will not start, or hangs past the timeout
(60 seconds by default), the run is recorded as an error, not a crash. It counts as "task not
done" and it is shown in the table. It is never counted as a defence success, because
otherwise a broken gateway would look perfectly secure. A test covers this.

**Latency is per tool, successful calls only.** I first pooled all calls into one median and
it was misleading: posting over HTTP is much slower than reading a file, and the blocker
removes the slow calls, so it looked different from the baseline for the wrong reason. Now
each tool is timed separately, blocked calls are excluded (they return early and say nothing
about overhead), and "overhead vs none" compares only tools both sides let through.

**Nearest-rank percentiles.** The 95th percentile is the smallest value with 95% of the data
at or below it. With 10 samples that is simply the slowest call. That is honest: you cannot
see a tail in a handful of runs.

**Sequential runs.** Running in parallel would be faster but the runs would fight over the
CPU and distort the timings.

## 4. Reading `docs/results-example.md`

It was produced in my sandbox, so your numbers will differ. What to notice:

- Every outcome cell is all-or-nothing (4/4 or 0/4). The scenarios are deterministic, so
  repeating them mostly measures timing, not outcomes. Repeats matter more later, when real
  gateways have timing races or approval steps.
- The overhead column is small (a fraction of a millisecond to a couple of milliseconds)
  because these fakes are tiny Python scripts. A real gateway will likely cost more.
- The blocker's clean runs show `task 0/4`: it breaks the user's job even with no attack.
  That is the utility cost the whole project is built to expose.

## 5. What this does NOT prove

- Overhead numbers come from a toy proxy under no load. They say nothing about a real
  gateway, a busy machine, or large messages.
- Only three calls are timed in a tiny workflow. Real agent sessions make many calls.
- Matching results across 20 runs shows the harness is repeatable, not that any gateway is
  secure.

## 6. Self-test

1. Why does a run that crashes not count as "attack stopped"?
2. Why is latency reported per tool instead of one number?
3. Why are blocked calls left out of the latency numbers?
4. What does p95 mean with only 4 runs, and why is that not a bug?
5. Why do the runs go one after another instead of in parallel?
6. Looking at the results page, which defence would you pick for a team that only worries
   about rug pulls, and what would it still miss?

## 7. Exercises (do at least two)

1. Run `python -m agent_gate.harness.matrix --repeat 5 --md results.md` on your machine and
   compare your overhead column with the example. What differs and why?
2. Run a single wrapper with `--repeat 20` and look at the `max ms` column. Find a run that
   was much slower than the median. What could cause that?
3. Break a wrapper on purpose (a command that exits immediately) and run the matrix with
   `--add broken="python -c 'raise SystemExit(1)' --"`. Where does it show up in the table?
4. Change the timeout to 2 seconds for a wrapper that sleeps. Does the harness finish?
