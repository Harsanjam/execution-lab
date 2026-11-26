# ADR 0003 · Freeze training and compare paired sessions

**Status** Accepted for version 1.0.0.

## Context

A strategy can look better on a single path because the market happened to move in its favour. A public result must identify the training data, the benchmark, the unit of comparison and uncertainty.

## Decision

Fit on seeds 0–511 in typical conditions. Use distinct seed ranges for each holdout regime and separate demo seeds. Run all schedules on each held-out tape. Estimate average savings and a 95% percentile bootstrap interval using complete paired sessions. Report absolute mean cost, 95th-percentile cost, wins and mean final trade size. [Evaluator](../../execution_lab/evaluation.py)

## Alternatives and consequences

Unpaired comparisons carry more market noise. Resampling individual child fills would break the order-level dependence introduced by inventory and the deadline. Pairing preserves within-session comparisons. The intervals describe variation from these simulated paths, conditional on one training run and fill model.

## Revisit when

A candidate tuned after viewing these outcomes needs fresh holdouts. With chronologically related historical sessions, consider date splits and resampling blocks that preserve dependence. [Splits and results](../evaluation.md) · [Pairing tests](../../tests/test_research.py)
