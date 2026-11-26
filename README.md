# Execution Lab

**When should a broker wait to fill a large order?** Execution Lab gives four strategies the same order, the same quotes and the same deadline. You can follow every decision, change one quote to see what the policy would do, and test whether a good result survives a different market.

The project explores a problem described in RBC Borealis’s public Aiden research. It uses an independently implemented, tabular reinforcement-learning policy and a synthetic market. All reported performance comes from modeled fills. [Research background](docs/methodology.md#research-background)

**[Try the live demo](https://harsanjam.github.io/execution-lab/)** · **[Walk through one order](docs/walkthrough.md)** · **[Architecture](docs/architecture.md)** · **[Decision log](docs/decisions/README.md)** · **[Changelog](CHANGELOG.md)**

For an offline copy, open the [standalone HTML](Execution-Lab.html), choose **Download raw file** on GitHub, and open the downloaded file in a browser.

![Cumulative shares bought and shares at the ask during a simulated liquidity shock. The learned policy pauses at 09:55 while TWAP buys 1,000 shares.](docs/assets/shock-replay.png)

## Run it locally

From the project root, use Python 3.11 or newer. The research pipeline and local server use the standard library.

```sh
python3 -m execution_lab replay --regime shock --seed 91001 --side buy --shares 12000 --out build/order.json
python3 -m execution_lab reproduce --out build
python3 -m unittest discover -s tests -v
python3 -m execution_lab serve --port 8000
```

Open [the local dashboard](http://127.0.0.1:8000), or open `build/Execution-Lab.html` directly. The first command writes the fill ledger. The second retrains the policy, scores it on held-out sessions, and produces a fresh dashboard and checksums.

## One decision you can inspect

At 09:55 ET on shock seed 91001, the learned policy has **4,000 shares left**. With **4,106 shares available at the ask**, it buys zero. Double that depth while holding time, inventory and spread fixed, and it buys **500 shares**. TWAP buys **1,000 shares** under either quote. The walkthrough shows how to reproduce those numbers from the CLI and in the browser. [Follow the replay](docs/walkthrough.md)

## How the pieces fit

```mermaid
flowchart TD
    Train["512 typical training sessions"] --> Fit["Estimate costs and transitions"]
    Fit --> Policy["Frozen policy and volume profile"]
    Policy --> E["Shared execution engine"]
    Quotes["Synthetic or imported quotes"] --> E
    E --> Ledger["Order ledger and cost breakdown"]
    E --> Bench["Paired holdout scores"]
    Ledger --> Demo["Offline dashboard"]
    Bench --> Demo
    Ledger --> API["Read-only HTTP API"]
    Bench --> API
```

The benchmark uses synthetic sessions only. The CSV and LOBSTER paths let you replay other quotes through the same engine. [Architecture and data flow](docs/architecture.md) · [Input formats](docs/data.md)

## What happened on unseen sessions?

Each regime has **256 held-out simulated buy orders of 12,000 shares**. Savings are baseline cost minus learned-policy cost. A positive number favours the learned policy. One basis point (bp) is 0.01%.

| Market condition | Mean savings vs TWAP | 95% paired interval | Mean savings vs liquidity rule |
| --- | ---: | ---: | ---: |
| Typical | +0.162 bp | +0.068 to +0.251 bp | +0.012 bp |
| Persistently thin | −0.494 bp | −0.741 to −0.250 bp | −0.170 bp |
| Temporary shock | +1.785 bp | +1.593 to +1.972 bp | +0.388 bp |

The temporary shock rewards waiting for liquidity to return. In persistently thin markets, the learned policy left **3,453 shares** for the final trade on average. TWAP left **1,000**. Against the simple liquidity rule in typical conditions, the interval includes zero. [Full benchmark, uncertainty and limitations](docs/evaluation.md)

## Explore the repository

| If you want to… | Start here |
| --- | --- |
| Understand an order from first quote to final cost | [End-to-end walkthrough](docs/walkthrough.md) |
| See where data, training and serving meet | [Architecture diagrams and component map](docs/architecture.md) |
| Understand the model, baselines and fill assumptions | [Research method](docs/methodology.md) |
| Reproduce or challenge a result | [Evaluation and data splits](docs/evaluation.md) |
| Import quote data or call the service | [Data guide](docs/data.md) · [CLI and HTTP reference](docs/reference.md) |
| Run tests, rebuild artifacts or package the project | [Development and release guide](docs/development.md) |
| Understand why a design was chosen or what changed | [Architecture decisions](docs/decisions/README.md) · [Changelog](CHANGELOG.md) |
