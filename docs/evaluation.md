# Evaluation and results

The experiment asks whether an adaptive policy improves execution cost relative to simpler schedules on unfamiliar sessions. It uses one frozen policy. Within each session, every strategy trades the same **12,000-share buy order** against the same quotes and pricing model.

## Experiment design

| Split | Seeds | Count | Purpose |
| --- | --- | ---: | --- |
| Training | 0–511 | 512 | Fit costs, quote transitions and volume profile in typical markets |
| Typical holdout | 20,000–20,255 | 256 | New paths under the training generator |
| Thin holdout | 21,000–21,255 | 256 | Test persistent low liquidity |
| Shock holdout | 22,000–22,255 | 256 | Test temporary stress and recovery |
| Interactive examples | 91,001 and 91,002 | 2 per regime | Explore both sides and three sizes |

A holdout observation is one complete session. Pairing strategies on each tape cancels some market-path noise. For each baseline, the evaluator subtracts learned shortfall from baseline shortfall, resamples the **256 paired differences** with replacement **2,000 times**, and reports the 2.5th and 97.5th percentiles of the resampled means. The 95th-percentile cost below is a different quantity. It describes an expensive outcome for an individual strategy. [Evaluation code](../execution_lab/evaluation.py)

## Absolute execution shortfall

Each cell gives **mean / 95th percentile** in basis points. Lower values are better.

| Regime | Learned | TWAP | Volume profile | Liquidity rule |
| --- | ---: | ---: | ---: | ---: |
| Typical | 3.033 / 8.370 | 3.194 / 8.297 | 3.166 / 8.059 | 3.044 / 8.555 |
| Thin | 6.126 / 16.571 | 5.632 / 13.404 | 5.616 / 13.260 | 5.956 / 16.219 |
| Shock | 3.619 / 10.937 | 5.404 / 11.928 | 4.522 / 10.520 | 4.006 / 10.896 |

## Paired savings

Positive savings favour the learned policy. “Won” counts sessions where it was cheaper, with a tolerance of 0.00000001 bp.

| Regime | Baseline | Mean savings (bp) | 95% paired interval (bp) | Won |
| --- | --- | ---: | ---: | ---: |
| Typical | TWAP | +0.162 | +0.068 to +0.251 | 61.3% |
| Typical | Volume profile | +0.134 | +0.047 to +0.215 | 59.4% |
| Typical | Liquidity rule | +0.012 | −0.027 to +0.048 | 50.8% |
| Thin | TWAP | −0.494 | −0.741 to −0.250 | 37.1% |
| Thin | Volume profile | −0.510 | −0.752 to −0.263 | 34.0% |
| Thin | Liquidity rule | −0.170 | −0.234 to −0.107 | 36.7% |
| Shock | TWAP | +1.785 | +1.593 to +1.972 | 87.5% |
| Shock | Volume profile | +0.904 | +0.750 to +1.049 | 81.2% |
| Shock | Liquidity rule | +0.388 | +0.324 to +0.452 | 80.9% |

The learned policy improves average cost against all three baselines under temporary shock. Its 95th-percentile cost in that regime still exceeds the volume profile’s. Under persistent thinness, its final child order averaged **3,453 shares**. An evenly spaced order left **1,000 shares**. The forced final trade exposes a cost of deferring execution. Under typical conditions, the interval against the liquidity rule spans zero.

## Reproduce or audit a number

```sh
python3 -m execution_lab reproduce --out build
```

```python
import json
from pathlib import Path
from statistics import fmean

report = json.loads(Path("build/benchmark.json").read_text())
thin = report["regimes"]["thin"]
raw = thin["session_shortfall_bps"]
savings = [base - learned for base, learned in zip(raw["twap"], raw["learned"])]
print(round(fmean(savings), 3))  # -0.494 bp
print(thin["policies"]["learned"]["mean_final_child_shares"])  # 3453.125
```

The complete shipped benchmark contains raw session costs, aggregate values, confidence intervals, seed ranges and the policy fingerprint. Arrays follow ascending seed order within each regime. [Benchmark JSON](../execution_lab/assets/benchmark.json)

## Limits and follow-up experiments

- **External validity.** The reported results cover synthetic quotes and modeled fills. Replaying historical quotes changes the market path, while fill prices remain hypothetical.
- **Fill realism.** The engine prices every child immediately and allows it to exceed displayed top-of-book size. It omits queue priority, partial fills, fees, latency, venue selection and permanent impact.
- **Uncertainty.** Each interval is conditional on one training run, one impact curve and one market generator. It quantifies variation among simulated paths. Comparing several baselines and regimes also produces multiple intervals.
- **Next experiment.** Freeze a candidate guardrail on remaining inventory near the deadline. Evaluate it on new seeds and held-out historical dates, reporting both mean and tail cost. Changing the model after viewing this benchmark makes these seeds development data for the next model.
