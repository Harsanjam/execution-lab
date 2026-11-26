# Changelog

## 1.0.0 · 2026-11-26

### Research and execution

- Added a finite-horizon model-based reinforcement-learning policy and TWAP, expected-volume and liquidity-aware baselines.
- Added deterministic typical, thin and shock market regimes with mandatory completion, side-aware fills and arrival-shortfall accounting.
- Added one-decision quote sensitivities for a halved spread and doubled displayed depth.
- Included a frozen policy and the complete paired benchmark on 768 held-out synthetic sessions.

### Interfaces and verification

- Added an offline dashboard with 36 replay cases, fill export and holdout views.
- Added a Python CLI, historical-quote CSV and LOBSTER import paths, and a read-only HTTP API.
- Added research, I/O, delivery and documentation checks, a container configuration, and a browser smoke test.

### Documentation and distribution

- Published a browsable README, an illustrated replay, architecture diagrams, an end-to-end walkthrough, and guides for methods, evaluation, data, interfaces and development.
- Recorded the rationale behind the model, simulator, holdout design and offline delivery. [Decision log](docs/decisions/README.md)
- Added automated publication of the static dashboard to GitHub Pages. [Publishing workflow](.github/workflows/pages.yml)
