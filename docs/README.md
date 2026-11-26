# Documentation

Execution Lab models the execution of an order whose side, quantity and deadline are already known. Start with one replay to see the model make a decision. The other guides explain how to reproduce that decision and judge whether it helped.

| Guide | What you will find |
| --- | --- |
| [Walkthrough](walkthrough.md) | A 12,000-share order, a changed quote, the final ledger and a failure case. |
| [Architecture](architecture.md) | System boundaries, decision order, frozen artifacts and how the service reads them. |
| [Research method](methodology.md) | Quote generation, state and action definitions, training objective, baselines and fill formula. |
| [Evaluation](evaluation.md) | Holdout seeds, paired estimates, uncertainty, tail costs and limitations. |
| [Data](data.md) | Schema, validation, timestamp behaviour and the historical-data adapter. |
| [Interface reference](reference.md) | Every CLI command, HTTP route, parameter and primary output field. |
| [Development](development.md) | Local setup, tests, CI, artifact verification and container operation. |
| [Decision log](decisions/README.md) | Accepted decisions, alternatives, trade-offs and reasons to revisit them. |
| [Changelog](../CHANGELOG.md) | Changes to the software and its public documentation. |
