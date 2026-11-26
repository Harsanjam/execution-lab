"""Convert a local LOBSTER message/book pair into causal five-minute snapshots."""

import csv
import io
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from pathlib import Path
from zoneinfo import ZoneInfo

from .market import CSV_FIELDS, STEPS, Quote, Tape

FILE_PATTERN = re.compile(r"(.+)_(\d{4}-\d{2}-\d{2})_(\d+)_(\d+)_(message|orderbook)_(\d+)\.csv$")


def from_lobster(messages: Path, book: Path, start: str) -> Tape:
    initial = datetime.fromisoformat(start)
    if initial.utcoffset() is None:
        raise ValueError("start must include a UTC offset")
    initial = initial.astimezone(ZoneInfo("America/New_York"))
    if messages.resolve() == book.resolve():
        raise ValueError("message and orderbook files must be distinct")
    m, b = FILE_PATTERN.fullmatch(messages.name), FILE_PATTERN.fullmatch(book.name)
    if m and b:
        fields = (1, 2, 3, 4, 6)
        if (m.group(5) != "message" or b.group(5) != "orderbook"
                or any(m.group(k) != b.group(k) for k in fields) or m.group(2) != initial.date().isoformat()):
            raise ValueError("LOBSTER symbol, date, time range or level mismatch")
    start_sec = Decimal(initial.hour * 3600 + initial.minute * 60 + initial.second) + Decimal(initial.microsecond) / 1_000_000
    targets = [start_sec + 300 * i for i in range(STEPS)]
    if targets[-1] >= 86_400:
        raise ValueError("replay window must fit in one exchange day")
    quotes, previous, top, halted = [], None, None, False

    def sample():
        i = len(quotes)
        if top is None or previous is None or targets[i] - previous > 300:
            raise ValueError(f"missing or stale quote at decision {i + 1}")
        if halted:
            raise ValueError(f"exchange halted at decision {i + 1}")
        ask, ask_size, bid, bid_size = (int(x) for x in top)
        quotes.append(Quote(initial + timedelta(minutes=5 * i), bid / 10_000, ask / 10_000, bid_size, ask_size))

    with messages.open(encoding="utf-8-sig", newline="") as msg, book.open(encoding="utf-8-sig", newline="") as ob:
        for line, (event, snapshot) in enumerate(zip_longest(csv.reader(msg), csv.reader(ob)), 1):
            if not event or len(event) < 6 or not snapshot or len(snapshot) < 4 or len(snapshot) % 4:
                raise ValueError(f"unpaired or malformed LOBSTER data at row {line}")
            try:
                now = Decimal(event[0])
            except InvalidOperation as exc:
                raise ValueError(f"invalid event timestamp at row {line}") from exc
            if not now.is_finite() or not 0 <= now < 86400 or (previous is not None and now < previous):
                raise ValueError(f"invalid or out-of-order event at row {line}")
            # Process all events at a boundary before sampling; never use the event after it.
            while len(quotes) < STEPS and targets[len(quotes)] < now:
                sample()
            if len(quotes) == STEPS:
                break
            if event[1] == "7":
                if event[4] not in ("-1", "0", "1"):
                    raise ValueError(f"invalid halt status at row {line}")
                halted = event[4] != "1"
            previous, top = now, snapshot[:4]
    if len(quotes) < STEPS and previous == targets[len(quotes)]:
        sample()
    if len(quotes) != STEPS:
        raise ValueError("LOBSTER data ended before the last decision")
    return Tape(tuple(quotes), f"lobster/{book.name}")


def quote_csv(tape):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for q in tape.quotes:
        writer.writerow((q.time.isoformat(), q.bid, q.ask, q.bid_size, q.ask_size))
    return buffer.getvalue().encode()
