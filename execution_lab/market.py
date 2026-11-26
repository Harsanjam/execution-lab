"""Observable quotes, deterministic synthetic sessions, and a strict CSV adapter."""

import csv
import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

STEPS = 12
LOT = 500
MAX_LOTS = 48
IMPACT = 6.0  # bps when a child order equals the displayed depth on its side
REGIMES = ("typical", "thin", "shock")
SIDES = ("buy", "sell")
DAY_START = datetime(2025, 1, 6, 14, 30, tzinfo=timezone.utc)
DEPTH_BOUNDS = (7_000, 15_000)
SPREAD_BOUNDS = (1.5, 3.0)
N_BUCKETS = 9


def integer(value, name, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name} must be an integer from {lower} to {upper}")
    return value


def check_order(shares, side):
    integer(shares, "shares", LOT, LOT * MAX_LOTS)
    if shares % LOT:
        raise ValueError(f"shares must be a multiple of {LOT}")
    if side not in SIDES:
        raise ValueError("side must be buy or sell")


@dataclass(frozen=True, slots=True)
class Quote:
    time: datetime
    bid: float
    ask: float
    bid_size: int
    ask_size: int

    def __post_init__(self):
        if self.time.utcoffset() is None:
            raise ValueError("timestamp must include a UTC offset")
        if not all(math.isfinite(x) and 0.000001 <= x <= 1e8 for x in (self.bid, self.ask)):
            raise ValueError("prices must be finite and in [0.000001, 100000000]")
        if self.bid > self.ask or self.spread_bps > 1000:
            raise ValueError("quote is crossed or spread exceeds 1000 bp")
        for name in ("bid_size", "ask_size"):
            integer(getattr(self, name), name, 1, 1_000_000_000)

    @property
    def mid(self):
        return (self.bid + self.ask) / 2

    @property
    def spread_bps(self):
        return (self.ask - self.bid) / self.mid * 10_000

    def depth(self, side):
        return self.ask_size if side == "buy" else self.bid_size

    def bucket(self, side):
        spread_bin = sum(self.spread_bps > edge for edge in SPREAD_BOUNDS)
        depth_bin = sum(self.depth(side) > edge for edge in DEPTH_BOUNDS)
        return spread_bin * 3 + depth_bin


@dataclass(frozen=True, slots=True)
class Tape:
    quotes: tuple[Quote, ...]
    source: str
    # Completed-interval market volumes are used only when fitting a volume forecast.
    volumes: tuple[int, ...] = ()

    def __post_init__(self):
        if len(self.quotes) != STEPS:
            raise ValueError(f"a session must contain exactly {STEPS} quotes")
        if any(b.time - a.time != timedelta(minutes=5) for a, b in zip(self.quotes, self.quotes[1:])):
            raise ValueError("quotes must be chronological and exactly five minutes apart")
        if self.volumes and (len(self.volumes) != STEPS or min(self.volumes) <= 0):
            raise ValueError("historical volumes must be positive and match the quote count")


def simulate(seed: int, regime: str = "typical") -> Tape:
    integer(seed, "seed", 0, 2_147_483_647)
    if regime not in REGIMES:
        raise ValueError("unknown market regime")
    rng = random.Random(seed)
    mid, liquidity = 100.0, rng.gauss(0, 0.45)
    quotes, volumes = [], []
    for t in range(STEPS):
        liquidity = 0.70 * liquidity + rng.gauss(0, 0.40)
        rhythm = 1 + 0.38 * math.cos(2 * math.pi * t / (STEPS - 1))
        stress = 2.2 if regime == "thin" else 1.0
        if regime == "shock" and 4 <= t <= 8:
            stress = 4.0
        depth = 12_000 * rhythm * math.exp(liquidity) / stress
        spread = max(0.40, 2.05 * stress * math.exp(-0.73 * liquidity + rng.gauss(0, 0.19)))
        half = mid * spread / 20_000
        quotes.append(Quote(
            DAY_START + timedelta(minutes=5 * t), mid - half, mid + half,
            max(100, int(depth * math.exp(rng.gauss(0, 0.15)))),
            max(100, int(depth * math.exp(rng.gauss(0, 0.15)))),
        ))
        volumes.append(max(1, int(depth * math.exp(rng.gauss(1.0, 0.25)))))
        # The next price change is unavailable to a strategy at this decision.
        mid *= 1 + rng.gauss(0, 1.6 * math.sqrt(stress)) / 10_000
    return Tape(tuple(quotes), f"synthetic/{regime}/{seed}", tuple(volumes))


CSV_FIELDS = ("timestamp", "bid", "ask", "bid_size", "ask_size")


def read_quotes(path: Path) -> Tape:
    quotes = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        if not rows.fieldnames or len(rows.fieldnames) != len(CSV_FIELDS) or set(rows.fieldnames) != set(CSV_FIELDS):
            raise ValueError("CSV header must contain " + ", ".join(CSV_FIELDS))
        for line, row in enumerate(rows, 2):
            if len(quotes) == STEPS:
                raise ValueError(f"expected exactly {STEPS} quotes")
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("incorrect field count")
                stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                quotes.append(Quote(stamp, float(row["bid"]), float(row["ask"]),
                                    int(row["bid_size"]), int(row["ask_size"])))
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
    return Tape(tuple(quotes), f"csv/{path.name}")
