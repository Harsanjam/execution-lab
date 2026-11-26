# Architecture

The unit of work is a parent order on one immutable tape of twelve quotes. A trainer produces one policy. Each replay reads that policy and runs all four strategies through the same fill calculation. The command line, dashboard and HTTP service all obtain their numbers from the Python engine.

## Modules and data ownership

| Component | Input | Output | Source |
| --- | --- | --- | --- |
| Market | Seed and regime, or validated CSV rows | Ordered tape of quotes and optional completed-interval volumes | [market.py](../execution_lab/market.py) |
| Historical adapter | Paired LOBSTER message and order-book files | Twelve as-of snapshots, exportable as quote CSV | [lobster.py](../execution_lab/lobster.py) |
| Trainer | Typical synthetic training sessions | Policy action table, expected volume profile, model specification and training metadata | [policy.py](../execution_lab/policy.py) |
| Execution engine | Tape, policy, side and shares | Four ledgers with child sizes, prices, remaining inventory and execution costs | [engine.py](../execution_lab/engine.py) |
| Evaluator | Frozen policy and disjoint holdout seeds | Session-level scores, paired intervals and tail costs | [evaluation.py](../execution_lab/evaluation.py) |
| Report builder | Policy, benchmark and demo seeds | Standalone HTML with 36 precomputed replay cases | [report.py](../execution_lab/report.py) · [UI source](../execution_lab/ui) |
| Service | Packaged policy and benchmark | Dashboard, replay JSON, full benchmark JSON and health response | [service.py](../execution_lab/service.py) |
| CLI | User command and arguments | Rebuild, replay, CSV conversion or local service | [__main__.py](../execution_lab/__main__.py) |

## From training to delivery

```mermaid
flowchart TD
    S["Training seeds 0 to 511"] --> F["Fit costs, transitions and volume profile"]
    F --> P["Frozen policy"]
    P --> H["Score held-out orders"]
    T["768 synthetic holdout tapes"] --> H
    H --> B["Benchmark with session-level scores"]
    P --> R["Generate demo replays"]
    D["Two demo seeds"] --> R
    B --> HTML["Standalone HTML"]
    R --> HTML
    B --> A["Read-only service"]
    P --> A
```

The CLI rebuild fits the model first and freezes it before any holdout replay. The offline file embeds the replay ledgers, summary statistics, CSS and JavaScript. Opening it from disk performs zero network requests to compute or retrieve results. A new seed can be evaluated from the CLI or API. The 36 embedded cases use three regimes, two seeds, two sides and three order sizes.

## One decision inside a replay

```mermaid
sequenceDiagram
    participant E as Execution engine
    participant T as Quote tape
    participant P as Scheduling policy
    participant L as Fill ledger
    loop Twelve decision times
        E->>T: Read the current quote
        T-->>E: Bid, ask and both sizes
        E->>P: Current quote, time, inventory and side
        P-->>E: Lots to execute
        E->>E: Price the fill and reduce inventory
        opt Detailed replay
            E->>P: Evaluate two changes to the current quote
            P-->>E: Two hypothetical child sizes
            E->>L: Record actual fill and sensitivities
        end
    end
    E->>L: Return reconciled order costs
```

“Fill ledger” denotes the in-memory rows in the engine. A zero-size action records a null fill price. A sensitivity calculation uses the inventory from immediately before that decision. It never changes the actual trajectory. Benchmark evaluation skips the detailed rows while using the same scheduling and pricing logic.

## Artifact identity and serving

The packaged `policy.json` includes schema and model dimensions. The loader checks every action against its inventory and checks that terminal actions complete the order. It computes `policy_sha256` over compact, sorted JSON bytes. The service verifies that the packaged benchmark names the same policy fingerprint before serving requests. `SHA256.json` from a rebuild hashes the actual files, including their trailing newlines where present. Those hashes answer a different question from the model fingerprint. [Policy validation](../execution_lab/policy.py) · [Release loading](../execution_lab/report.py)

The WSGI application loads the release at startup, prebuilds the dashboard once, and serializes the benchmark once. A replay request creates fresh local state. It reads the frozen policy and cannot mutate it. The CLI development server binds to loopback. The optional container serves the same application through Waitress. [Service reference](reference.md) · [Operating guide](development.md)

## What each result can tell you

A matched replay isolates scheduling differences inside the chosen fill model. Quotes are exogenous, so one strategy’s trades cannot change another’s future market path. Historical input replaces the quote tape, while the child orders and fill prices remain simulated. [Evaluation assumptions](evaluation.md) · [Decision record for the fill model](decisions/0002-shared-fill-model.md)
