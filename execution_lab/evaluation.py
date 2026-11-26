"""Predefined paired holdouts and deterministic session-level uncertainty intervals."""

import math
import random
from statistics import fmean

from .engine import STRATEGIES, run
from .market import REGIMES, simulate
from .policy import Policy

HOLDOUT_START = 20_000
HOLDOUT_N = 256
BOOTSTRAPS = 2_000
EVAL_SHARES = 12_000


def quantile(values, p):
    ordered = sorted(values)
    pos = (len(ordered) - 1) * p
    i = int(pos)
    return ordered[i] + (pos - i) * (ordered[math.ceil(pos)] - ordered[i])


def paired_savings(baseline, learned, seed, repeats=BOOTSTRAPS):
    if not baseline or len(baseline) != len(learned):
        raise ValueError("paired comparisons require equal non-empty samples")
    delta = [b - a for b, a in zip(baseline, learned)]
    rng = random.Random(seed)
    means = [fmean(rng.choices(delta, k=len(delta))) for _ in range(repeats)]
    return {"mean_bps": round(fmean(delta), 6), "ci_low": round(quantile(means, .025), 6),
            "ci_high": round(quantile(means, .975), 6), "win_rate": sum(x > 1e-8 for x in delta) / len(delta),
            "tie_rate": sum(abs(x) <= 1e-8 for x in delta) / len(delta)}


def evaluate(policy: Policy, count=HOLDOUT_N, repeats=BOOTSTRAPS):
    if type(count) is not int or not 1 <= count <= 1000 or type(repeats) is not int or repeats < 2:
        raise ValueError("invalid evaluation size")
    results = {}
    for index, regime in enumerate(REGIMES):
        start = HOLDOUT_START + 1000 * index
        costs = {name: [] for name in STRATEGIES}
        deadlines = {name: [] for name in STRATEGIES}
        for seed in range(start, start + count):
            tape = simulate(seed, regime)
            for name in STRATEGIES:
                summary = run(tape, EVAL_SHARES, "buy", name, policy, ledger=False)["summary"]
                costs[name].append(summary["shortfall_bps"])
                deadlines[name].append(summary["final_child_shares"])
        results[regime] = {
            "first_seed": start, "last_seed": start + count - 1,
            "policies": {name: {"mean_bps": round(fmean(values), 6), "p95_bps": round(quantile(values, .95), 6),
                                "mean_final_child_shares": fmean(deadlines[name])} for name, values in costs.items()},
            "paired": {name: paired_savings(costs[name], costs["learned"], start, repeats)
                       for name in STRATEGIES if name != "learned"},
            "session_shortfall_bps": costs,
        }
    return {"schema": 1, "policy_sha256": policy.identity, "regimes": results, "per_regime": count,
            "shares": EVAL_SHARES, "side": "buy", "bootstrap_replicates": repeats,
            "units": "arrival implementation shortfall in basis points; positive is a cost"}
