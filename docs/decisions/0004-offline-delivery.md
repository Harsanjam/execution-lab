# ADR 0004 · Generate an offline dashboard from Python results

**Status** Accepted for version 1.0.0.

## Context

A reader should be able to inspect an order in a browser without setting up Python or trusting a second implementation of the financial math. A developer still needs fresh scenarios, raw outputs and programmatic access.

## Decision

Use the Python engine to generate all 36 featured cases and embed them with the UI in a single HTML file. Publish that file to GitHub Pages. Offer new seeds through a read-only WSGI API and the CLI. Bundle the validated policy and benchmark with the Python distribution. [Report builder](../../execution_lab/report.py) · [Service](../../execution_lab/service.py)

## Alternatives and consequences

A JavaScript implementation of the simulator would run arbitrary seeds on the static page but would require a separate parity contract for all financial calculations. A hosted Python-only app would require a running backend for every viewer. Precomputation keeps the static case ledgers identical to the Python outputs. The featured case set remains finite and increases download size with each added scenario.

## Revisit when

Revisit if many more cases or longer tapes make the standalone file unwieldy, or if users need arbitrary live calculations in the browser. The delivery tests compare each embedded case with an independent engine call. [Delivery tests](../../tests/test_delivery.py)
