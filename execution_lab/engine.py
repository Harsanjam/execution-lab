"""One matching model and one decision clock for every scheduling policy."""

import math
from dataclasses import replace

from .market import IMPACT, LOT, STEPS, Quote, Tape, check_order
from .policy import Policy

STRATEGIES = ("learned", "twap", "volume", "liquidity")
NAMES = {"learned": "Learned policy", "twap": "TWAP", "volume": "Volume profile", "liquidity": "Liquidity rule"}


def nearest(number):
    return math.floor(number + 0.5)


def decide(name: str, step: int, remaining: int, total: int, quote: Quote, side: str, policy: Policy) -> int:
    """Return integer lots using only the current quote, inventory and frozen model."""
    if step == STEPS - 1:
        return remaining
    if name == "learned":
        return policy.table[step][quote.bucket(side)][remaining]
    if name == "liquidity":
        pace = math.sqrt(quote.depth(side) / 12_000 * 2.05 / max(quote.spread_bps, 0.4))
        target = remaining / (STEPS - step) * max(0.45, min(1.8, pace))
    else:
        if name == "twap":
            fraction = (step + 1) / STEPS
        elif name == "volume":
            fraction = sum(policy.profile[:step + 1])
        else:
            raise ValueError("unknown strategy")
        target = total * fraction - (total - remaining)
    return min(remaining, max(0, nearest(target)))


def quote_sensitivity(name, step, remaining, total, quote, side, policy):
    """Re-evaluate the current decision only; inventory and future quotes stay fixed."""
    half_width = (quote.ask - quote.bid) / 4
    tighter = replace(quote, ask=quote.mid + half_width, bid=quote.mid - half_width)
    result = {"half_spread_shares": LOT * decide(name, step, remaining, total, tighter, side, policy),
              "double_depth_shares": None}
    if quote.depth(side) <= 500_000_000:
        field = "ask_size" if side == "buy" else "bid_size"
        deeper = replace(quote, **{field: 2 * quote.depth(side)})
        result["double_depth_shares"] = LOT * decide(name, step, remaining, total, deeper, side, policy)
    return result


def run(tape: Tape, shares: int, side: str, name: str, policy: Policy, *, ledger=True):
    check_order(shares, side)
    if name not in STRATEGIES:
        raise ValueError("unknown strategy")
    sign = 1 if side == "buy" else -1
    total = remaining = shares // LOT
    arrival = tape.quotes[0].mid
    notional = timing = spread = impact = 0.0
    rows = []
    for step, quote in enumerate(tape.quotes):
        before = remaining
        action = decide(name, step, remaining, total, quote, side, policy)
        if not 0 <= action <= remaining:
            raise RuntimeError("strategy violated its inventory constraint")
        size = action * LOT
        half = quote.spread_bps / 2
        pressure = IMPACT * math.sqrt(size / quote.depth(side))
        price = quote.mid * (1 + sign * (half + pressure) / 10_000)
        remaining -= action
        notional += size * price
        # All components use arrival-mid denominators, including friction at a later mid.
        timing += size * sign * (quote.mid / arrival - 1) * 10_000
        spread += size * quote.mid / arrival * half
        impact += size * quote.mid / arrival * pressure
        if ledger:
            rows.append({"step": step, "shares": size, "remaining": remaining * LOT,
                         "fill": round(price, 8) if size else None,
                         "bucket": quote.bucket(side),
                         "what_if": quote_sensitivity(name, step, before, total, quote, side, policy)})
    if remaining:
        raise RuntimeError("incomplete execution")
    avg = notional / shares
    summary = {
        "average_fill": round(avg, 8), "shortfall_bps": round(sign * (avg / arrival - 1) * 10_000, 8),
        "timing_bps": round(timing / shares, 8), "spread_bps": round(spread / shares, 8),
        "impact_bps": round(impact / shares, 8), "cost_dollars": round(sign * (avg - arrival) * shares, 6),
        "final_child_shares": size,
    }
    return {"summary": summary, "fills": rows}


def replay(tape: Tape, shares: int, side: str, policy: Policy):
    check_order(shares, side)
    market = [{"time": q.time.isoformat(), "mid": round(q.mid, 8), "spread_bps": round(q.spread_bps, 5),
               "bid_size": q.bid_size, "ask_size": q.ask_size} for q in tape.quotes]
    return {
        "schema": 1, "source": tape.source, "side": side, "shares": shares, "policy_sha256": policy.identity,
        "arrival_mid": tape.quotes[0].mid, "market": market,
        "strategies": {name: run(tape, shares, side, name, policy) for name in STRATEGIES},
    }
