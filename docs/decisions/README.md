# Architecture decision log

These records describe decisions implemented in the initial public version. Each entry gives the problem, the chosen approach, a trade-off and a concrete reason to revisit it.

| ID | Decision | Status |
| --- | --- | --- |
| [0001](0001-tabular-policy.md) | Fit an interpretable finite-horizon policy | Accepted |
| [0002](0002-shared-fill-model.md) | Compare every strategy on one tape and fill model | Accepted |
| [0003](0003-paired-evaluation.md) | Freeze the training split and evaluate paired session differences | Accepted |
| [0004](0004-offline-delivery.md) | Generate an offline dashboard from the Python engine | Accepted |

When a decision changes, add a new record and link it to the superseded one. The [changelog](../../CHANGELOG.md) describes what readers of a release will observe.
