"""Fit a finite-horizon Markov model from separate training sessions and solve it."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .market import DEPTH_BOUNDS, IMPACT, LOT, MAX_LOTS, N_BUCKETS, SIDES, SPREAD_BOUNDS, STEPS, simulate

TRAIN_SESSIONS = 512
PRIOR_WEIGHT = 6
SPEC = {
    "schema": 1, "steps": STEPS, "lot": LOT, "max_lots": MAX_LOTS, "impact_bps": IMPACT,
    "spread_edges_bps": list(SPREAD_BOUNDS), "depth_edges_shares": list(DEPTH_BOUNDS),
}


def canonical(data) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(data):
    return hashlib.sha256(canonical(data)).hexdigest()


@dataclass(frozen=True)
class Policy:
    table: tuple
    profile: tuple[float, ...]
    identity: str

    @classmethod
    def from_dict(cls, obj):
        if not isinstance(obj, dict) or obj.get("spec") != SPEC:
            raise ValueError("policy specification does not match the execution engine")
        table, profile = obj.get("actions", []), obj.get("volume_profile", [])
        if not isinstance(table, list) or not isinstance(profile, list) or len(table) != STEPS or len(profile) != STEPS:
            raise ValueError("invalid policy horizon")
        for t, step in enumerate(table):
            if not isinstance(step, list) or len(step) != N_BUCKETS:
                raise ValueError("invalid quote buckets")
            for actions in step:
                if not isinstance(actions, list) or len(actions) != MAX_LOTS + 1:
                    raise ValueError("invalid inventory dimension")
                for remaining, action in enumerate(actions):
                    if type(action) is not int or not 0 <= action <= remaining:
                        raise ValueError("policy proposes an invalid action")
                    if t == STEPS - 1 and action != remaining:
                        raise ValueError("policy misses the execution deadline")
        if not all(type(p) in (float, int) and 0 < p <= 1 for p in profile) or abs(sum(profile) - 1) > 1e-8:
            raise ValueError("invalid market volume profile")
        frozen = tuple(tuple(tuple(row) for row in step) for step in table)
        return cls(frozen, tuple(profile), fingerprint(obj))

    @classmethod
    def load(cls, path: Path):
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


def fit(n_sessions=TRAIN_SESSIONS):
    """Estimate quote costs and transitions, then use the Bellman recursion."""
    if type(n_sessions) is not int or not 1 <= n_sessions <= 10_000:
        raise ValueError("training sessions must be in [1, 10000]")
    samples = [[[0, 0.0, 0.0] for _ in range(N_BUCKETS)] for _ in range(STEPS)]
    counts = [[[0] * N_BUCKETS for _ in range(N_BUCKETS)] for _ in range(STEPS - 1)]
    volume_profile = [0.0] * STEPS
    for seed in range(n_sessions):
        tape = simulate(seed)
        total_vol = sum(tape.volumes)
        for t, quote in enumerate(tape.quotes):
            volume_profile[t] += tape.volumes[t] / total_vol
            for side in SIDES:
                bucket = quote.bucket(side)
                cell = samples[t][bucket]
                cell[0] += 1
                cell[1] += quote.spread_bps / 2
                cell[2] += 1 / math.sqrt(quote.depth(side))
                if t + 1 < STEPS:
                    counts[t][bucket][tape.quotes[t + 1].bucket(side)] += 1
    # Pooled observations in the same bucket anchor sparse per-time estimates.
    pooled = [[sum(samples[t][b][i] for t in range(STEPS)) for i in range(3)] for b in range(N_BUCKETS)]
    table = [None] * STEPS
    future = [[0.0] * (MAX_LOTS + 1) for _ in range(N_BUCKETS)]
    for t in reversed(range(STEPS)):
        values, choices = [], []
        if t < STEPS - 1:
            marginal = [1 + sum(row[b] for row in counts[t]) for b in range(N_BUCKETS)]
            weight = sum(marginal)
        for b in range(N_BUCKETS):
            n, spread_sum, inverse_sum = samples[t][b]
            pn, pspread, pinverse = pooled[b]
            # Explicit priors also cover buckets entirely absent in tiny training sets.
            prior_spread = pspread / pn if pn else (1.1, 2.1, 4.5)[b // 3] / 2
            prior_inverse = pinverse / pn if pn else 1 / math.sqrt((4_500, 10_500, 22_000)[b % 3])
            half = (spread_sum + PRIOR_WEIGHT * prior_spread) / (n + PRIOR_WEIGHT)
            inverse = (inverse_sum + PRIOR_WEIGHT * prior_inverse) / (n + PRIOR_WEIGHT)
            immediate = [a * (half + IMPACT * math.sqrt(a * LOT) * inverse) for a in range(MAX_LOTS + 1)]
            if t == STEPS - 1:
                choices.append(list(range(MAX_LOTS + 1)))
                values.append(immediate)
                continue
            row = counts[t][b]
            denom = sum(row) + PRIOR_WEIGHT
            probs = [(c + PRIOR_WEIGHT * m / weight) / denom for c, m in zip(row, marginal)]
            continuation = [sum(p * future[k][r] for k, p in enumerate(probs)) for r in range(MAX_LOTS + 1)]
            actions, costs = [], []
            for remaining in range(MAX_LOTS + 1):
                candidates = [immediate[a] + continuation[remaining - a] for a in range(remaining + 1)]
                action = min(range(remaining + 1), key=candidates.__getitem__)
                actions.append(action)
                costs.append(candidates[action])
            choices.append(actions)
            values.append(costs)
        table[t], future = choices, values
    return {
        "spec": SPEC, "method": "empirical finite-horizon model-based RL",
        "training": {"regime": "typical", "first_seed": 0, "sessions": n_sessions, "prior_weight": PRIOR_WEIGHT},
        "volume_profile": [v / n_sessions for v in volume_profile], "actions": table,
    }
