# Research method

An execution algorithm receives an existing buy or sell order. Its choices concern *how much to trade now*. In this experiment the client fixes the total quantity and the deadline. Prices move between decisions, and trading more at once raises the modeled cost per share.

## The market seen by a policy

A synthetic session starts from a $100 midprice and emits twelve five-minute quotes. The quoted spread is the difference between best ask and best bid, measured relative to their midpoint. Displayed depth is the number of shares available at the ask for a buy or the bid for a sell. A strategy sees the present quote, side, time and inventory. Only the training code can use completed-interval volumes to estimate an expected volume profile. [Market generator](../execution_lab/market.py)

| Regime | Liquidity disturbance | Use |
| --- | --- | --- |
| Typical | Persistent random liquidity, an intrawindow depth pattern and small price changes | Training and independent holdout |
| Thin | Stress multiplier 2.2 at all twelve decisions | Out-of-distribution holdout |
| Shock | Stress multiplier 4 at decisions 5–9 and 1 elsewhere | Out-of-distribution holdout |

The multiplier lowers typical depth, widens spreads and raises price volatility. Midprice innovations have zero mean in the generator. The model receives no regime label. Its own trades have temporary cost at execution and leave the next quoted midprice unchanged.

## What the model learns

The policy is a finite-horizon Markov decision process fitted on **512 typical sessions**. “Model-based” refers to estimating the cost and transition model, then solving for a policy. At inference the policy is a lookup table.

| State variable | Representation |
| --- | --- |
| Time | Decision index 0–11 |
| Inventory | 0–48 remaining lots, each representing 500 shares |
| Spread | Up to 1.5 bp, above 1.5 to 3 bp, or above 3 bp |
| Side-specific depth | Up to 7,000 shares, above 7,000 to 15,000 shares, or above 15,000 shares |
| Action | Whole lots from zero to the remaining inventory. At the deadline the only action is to fill the remainder. |

The spread and depth categories give nine quote buckets. The table contains 12 × 49 × 9 = **5,292 entries**. Both trade sides contribute observations during fitting. For each time and bucket the trainer estimates mean half-spread, mean inverse square-root depth and the distribution of next quote buckets. A prior with weight six shares information across time or quote states when observations are sparse. [Trainer and stored specification](../execution_lab/policy.py)

Working backward, the model scores every feasible action by combining its immediate cost with expected future cost. Here `r` denotes remaining lots, `a` is the number to execute now, and `b` is the current quote bucket.

$$
V_t(r,b)=\min_{0\le a\le r}\left[C_t(a,b)+\sum_{b'}P_t(b'\mid b)V_{t+1}(r-a,b')\right].
$$

The cost is in lot-basis-points, proportional to the action size. At the last decision the trainer sets the value to the cost of executing all remaining lots. The risk-neutral training objective contains expected spread and impact costs. Realized price timing enters the evaluation metric. This distinction helps explain why a policy can save average cost yet finish with more inventory and worse tail risk. [Evaluation](evaluation.md)

## Baselines

| Strategy | Decision rule |
| --- | --- |
| TWAP | Follow an evenly rising cumulative share target. Round cumulative targets to whole lots. |
| Volume profile | Follow the average normalized interval-volume pattern across the training sessions, rounded to lots. The estimate is frozen for all holdouts. |
| Liquidity rule | Start with remaining lots divided by remaining decisions. Multiply by the square root of `(depth / 12,000) × (2.05 / max(spread_bps, 0.4))`, clipped to 0.45–1.8, then round and bound by inventory. |

All strategies must buy or sell the same total quantity and finish at the same decision. In this project “volume profile” names a schedule. The results table scores that schedule against the arrival midprice. [Scheduling rules](../execution_lab/engine.py)

## From a quote to a fill

For a child of `q` shares facing `D` displayed shares, the modeled impact per share is `6 × √(q/D)` bp. Add the half-spread in bp, then move the current midprice in the adverse direction. The direction sign `s` is +1 on a buy and −1 on a sell.

$$
P_{\rm fill}=m_t\left[1+s\frac{\text{half-spread}_{bp}+6\sqrt{q/D}}{10{,}000}\right].
$$

For example, on a flat $100 market with a 2 bp spread and 10,000 displayed shares, buying 1,000 shares pays 1 bp of half-spread and about 1.897 bp of impact. The child fills at about **$100.02897**. A symmetric sell fills at **$99.97103**. This case has an analytical check in the [research tests](../tests/test_research.py).

Parent-order shortfall in basis points is `s × 10,000 × (average fill price / arrival midprice − 1)`. The averages are share-weighted. Positive shortfall costs the client money. The engine also computes dollar cost and decomposes the total into market timing, spread and impact using the same arrival denominator.

## Research background

RBC Borealis describes how Aiden handles sequential decisions under a client’s execution objective. Execution Lab borrows the research question and uses a separately built tabular model and quote simulator. [RBC Borealis, *Aiden – Reinforcement learning for order execution*](https://rbcborealis.com/research-blogs/aiden-reinforcement-learning-for-order-execution/)

Almgren and Chriss provide a formal treatment of execution cost and timing risk. The six-basis-point coefficient and square-root cost curve in this project are illustrative simulator assumptions. [Almgren and Chriss, *Optimal execution of portfolio transactions*](https://doi.org/10.21314/JOR.2001.041)
