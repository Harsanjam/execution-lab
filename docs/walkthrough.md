# Walk through one order

A client wants to buy **12,000 shares** during the hour beginning at **09:30 ET**. This example uses the temporary-shock regime and seed **91001**. The initial midprice is **$100**, making one basis point of cost worth **$120** on the parent order.

## 1. Inspect the first five trades

In the [offline dashboard](../Execution-Lab.html), choose **Liquidity shock**, **Buy**, **12,000 shares**, and seed **91001**. Select **Learned policy**. Its first five child orders are 1,500, 2,500, 2,000, 1,500 and 500 shares. By 09:55 it has filled 8,000 shares and has 4,000 left. TWAP fills 1,000 shares at each decision.

## 2. Change one input

Move the slider to **decision 6 of 12, 09:55 ET**. The spread has widened to **6.1921 bp**, and the best ask displays **4,106 shares**. The policy places zero shares. Expand **What if the quote changed?** Halving the spread still yields zero at this state. Doubling depth to 8,212 shares yields a 500-share order. The 7,000-share depth boundary moves the quote into a different learned bucket. [State definitions](methodology.md)

Select **TWAP** at the same time. It buys 1,000 shares under all three quotes. Compare the two schedules in the **Fill ledger** or use **Export fills** to download all 48 strategy/decision rows.

## 3. Reproduce it from the command line

Run from the repository root with Python 3.11 or newer.

```sh
python3 -m execution_lab replay --regime shock --seed 91001 --side buy --shares 12000 --out build/order.json
```

```python
import json
from pathlib import Path

replay = json.loads(Path("build/order.json").read_text())
learned = replay["strategies"]["learned"]
tick = learned["fills"][5]
print(replay["market"][5]["ask_size"], tick["shares"], tick["what_if"]["double_depth_shares"])
# 4106 0 500
for name in ("learned", "twap", "volume", "liquidity"):
    result = replay["strategies"][name]["summary"]
    print(name, round(result["shortfall_bps"], 3), round(result["cost_dollars"], 2))
```

| Strategy | Arrival shortfall | Estimated cost vs buying at the arrival midprice |
| --- | ---: | ---: |
| Learned policy | 4.219 bp | $506.30 |
| TWAP | 6.376 bp | $765.16 |
| Volume profile | 6.027 bp | $723.18 |
| Liquidity rule | 5.051 bp | $606.11 |

For the learned policy, timing contributed 1.819 bp, spread 0.854 bp, and impact 1.546 bp. The sum is 4.219 bp. TWAP cost about **$259 more** on this simulated path.

## 4. Challenge the example

Switch to **Benchmark → Thin liquidity**. Across 256 new seeds, the learned policy’s mean cost was **6.126 bp**, versus **5.632 bp** for TWAP. At the last decision it still needed to buy 3,453 shares on average. The shock example gives one explanation for waiting. The persistent-thin experiment shows its cost when better quotes fail to arrive. [Full results and uncertainty](evaluation.md)

To try a different side and size on a fresh session, run:

```sh
python3 -m execution_lab replay --regime thin --seed 412 --side sell --shares 6000 --out build/sell.json
```
