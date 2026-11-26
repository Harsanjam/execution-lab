# ADR 0002 · Compare strategies on one tape and fill model

**Status** Accepted for version 1.0.0.

## Context

To compare scheduling policies, an order needs consistent prices, side conventions, inventory limits and a deadline. Different fills or future quotes for each strategy would mix policy effects with market-path variation.

## Decision

Give every strategy the same immutable sequence of quotes. At each decision, cross half the spread and charge a square-root temporary-impact proxy. Complete all remaining inventory at the final decision. Use the same engine for buy and sell orders, imported quotes, UI cases and holdout scores. [Engine](../../execution_lab/engine.py)

## Alternatives and consequences

A matching-engine simulation could model queues, cancellations, partial fills and permanent impact. It would need orders and calibration data beyond a twelve-snapshot tape. The shared model makes accounting and policy comparisons reproducible. It also assumes immediate completion of a child, even when its quantity exceeds the displayed top level. Model-generated savings depend on that assumption.

## Revisit when

Revisit the fill model when measured order executions or richer exchange data are available. Validate predicted costs against those observations before reinterpreting results. [Input contracts](../data.md) · [Cost and inventory tests](../../tests/test_research.py)
