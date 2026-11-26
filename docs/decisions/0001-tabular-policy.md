# ADR 0001 · Fit an interpretable finite-horizon policy

**Status** Accepted for version 1.0.0.

## Context

A broker must fill a fixed number of shares before a known deadline. The experiment needs to explain a specific action at a specific time, including how that action changes when one aspect of a quote changes.

## Decision

Estimate execution costs and transitions between nine spread/depth conditions using typical synthetic sessions. Solve the finite-horizon dynamic program backward, store a table indexed by decision time, remaining lots and quote condition, and freeze it before evaluation. The deployed lookup has 5,292 entries. [Trainer](../../execution_lab/policy.py)

## Alternatives and consequences

A deep policy could represent a richer quote history and continuous inputs. It would introduce a larger training pipeline and make individual actions harder to audit. A fixed heuristic is easy to inspect and serves as a useful baseline. The table makes identical states repeatable and allows exact one-input sensitivities, but two different markets can occupy the same bucket.

## Revisit when

Revisit the representation if evidence from held-out historical sessions shows material differences inside the same bucket, or if longer horizons and finer inventory increments make the table impractical. Compare the candidate against the liquidity rule as well as TWAP. [Research tests](../../tests/test_research.py) · [Evaluation](../evaluation.md)
