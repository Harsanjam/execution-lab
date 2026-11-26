"""Build a network-free HTML explorer from the exact Python replay results."""

import json
import os
import tempfile
from pathlib import Path

from . import __version__
from .engine import NAMES, replay
from .market import REGIMES, SIDES, simulate
from .policy import Policy, canonical

PACKAGE = Path(__file__).resolve().parent
ASSETS = PACKAGE / "assets"
DEMO_SEEDS = (91_001, 91_002)
DEMO_SIZES = (6_000, 12_000, 24_000)


def atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_release():
    model = Policy.load(ASSETS / "policy.json")
    benchmark = json.loads((ASSETS / "benchmark.json").read_text(encoding="utf-8"))
    if benchmark.get("schema") != 1 or benchmark.get("policy_sha256") != model.identity:
        raise ValueError("benchmark and policy are from different releases")
    return model, benchmark


def dashboard(model, benchmark):
    cases = {}
    for regime in REGIMES:
        for seed in DEMO_SEEDS:
            tape = simulate(seed, regime)
            for side in SIDES:
                for size in DEMO_SIZES:
                    cases[f"{regime}/{seed}/{side}/{size}"] = replay(tape, size, side, model)
    summary = {**benchmark, "regimes": {
        k: {col: value for col, value in row.items() if col != "session_shortfall_bps"}
        for k, row in benchmark["regimes"].items()}}
    payload = {"version": __version__, "names": NAMES, "cases": cases, "benchmark": summary}
    ui = PACKAGE / "ui"
    html = (ui / "index.html").read_text(encoding="utf-8")
    # JSON remains inert inside its script element even if a future source contains markup.
    data = canonical(payload).decode().replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (html.replace("/*__STYLE__*/", (ui / "style.css").read_text(encoding="utf-8"))
            .replace("/*__SCRIPT__*/", (ui / "app.js").read_text(encoding="utf-8"))
            .replace("__EXPERIMENT_DATA__", data)).encode()
