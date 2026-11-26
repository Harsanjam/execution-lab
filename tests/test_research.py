import copy
import json
import math
import unittest
from dataclasses import replace
from datetime import timedelta
from statistics import fmean

from execution_lab.engine import STRATEGIES, decide, replay, run
from execution_lab.evaluation import HOLDOUT_START, evaluate, paired_savings, quantile
from execution_lab.market import DAY_START, IMPACT, LOT, MAX_LOTS, REGIMES, STEPS, Quote, Tape, simulate
from execution_lab.policy import TRAIN_SESSIONS, Policy, fit
from execution_lab.report import ASSETS, DEMO_SEEDS, load_release


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.benchmark = load_release()

    def test_market_reproducibility(self):
        self.assertEqual(simulate(52), simulate(52))
        self.assertNotEqual(simulate(52), simulate(53))
        self.assertNotEqual(simulate(52), simulate(52, "thin"))

    def test_strategies_complete_every_supported_order(self):
        for side in ("buy", "sell"):
            for regime in REGIMES:
                tape = simulate(28392, regime)
                for lots in range(1, MAX_LOTS + 1):
                    for strategy in STRATEGIES:
                        fills = run(tape, lots * LOT, side, strategy, self.policy)["fills"]
                        self.assertEqual(sum(f["shares"] for f in fills), lots * LOT)
                        self.assertEqual(fills[-1]["remaining"], 0)
                        self.assertTrue(all(f["shares"] >= 0 and f["shares"] % LOT == 0 and f["remaining"] >= 0 for f in fills))

    def test_cash_ledger_reconciles_on_both_sides(self):
        for side, sign in (("buy", 1), ("sell", -1)):
            r = replay(simulate(192, "shock"), 16_000, side, self.policy)
            for result in r["strategies"].values():
                metric = result["summary"]
                cash = sum(f["shares"] * (f["fill"] or 0) for f in result["fills"])
                self.assertAlmostEqual(cash / r["shares"], metric["average_fill"], places=7)
                self.assertAlmostEqual(sign * (cash - r["shares"] * r["arrival_mid"]), metric["cost_dollars"], places=3)
                self.assertAlmostEqual(metric["shortfall_bps"],
                                       sum(metric[k] for k in ("timing_bps", "spread_bps", "impact_bps")), places=6)

    def test_fixed_market_has_analytic_spread_and_impact_cost(self):
        quotes = tuple(Quote(DAY_START + timedelta(minutes=5*t), 99.99, 100.01, 10_000, 10_000) for t in range(STEPS))
        tape = Tape(quotes, "constant")
        # Each TWAP child trades 1,000 shares at one bp half-spread plus 6 sqrt(0.1) bp.
        for side in ("buy", "sell"):
            s = run(tape, 12_000, side, "twap", self.policy)["summary"]
            self.assertAlmostEqual(s["shortfall_bps"], 1 + IMPACT * math.sqrt(.1), places=6)
            self.assertEqual(s["timing_bps"], 0.0)

    def test_outcome_is_unchanged_by_future_information_until_it_arrives(self):
        a = simulate(809)
        b = Tape(a.quotes[:5] + simulate(814, "thin").quotes[5:], "different future", tuple([999_999] * STEPS))
        for strategy in STRATEGIES:
            fa = run(a, 12_000, "buy", strategy, self.policy)["fills"]
            fb = run(b, 12_000, "buy", strategy, self.policy)["fills"]
            self.assertEqual(fa[:5], fb[:5])

    def test_heldout_realized_volumes_are_inaccessible(self):
        a = simulate(19539)
        b = replace(a, volumes=tuple(reversed(a.volumes)))
        for strategy in STRATEGIES:
            self.assertEqual(run(a, 24_000, "sell", strategy, self.policy),
                             run(b, 24_000, "sell", strategy, self.policy))

    def test_every_policy_must_fill_at_deadline(self):
        quote = simulate(42139).quotes[-1]
        for s in STRATEGIES:
            self.assertEqual(decide(s, STEPS - 1, 21, 24, quote, "buy", self.policy), 21)

    def test_counterfactuals_hold_inventory_and_clock_fixed(self):
        tape = simulate(91_001, "shock")
        result = replay(tape, 12_000, "buy", self.policy)
        tick = 5
        for name, result_by_policy in result["strategies"].items():
            fill = result_by_policy["fills"][tick]
            original_lots = (fill["remaining"] + fill["shares"]) // LOT
            quote = tape.quotes[tick]
            deeper = replace(quote, ask_size=2 * quote.ask_size)
            expected = decide(name, tick, original_lots, 24, deeper, "buy", self.policy) * LOT
            self.assertEqual(fill["what_if"]["double_depth_shares"], expected)
        learned = result["strategies"]["learned"]["fills"][tick]
        self.assertEqual((learned["shares"], learned["what_if"]["double_depth_shares"]), (0, 500))
        steady = result["strategies"]["twap"]["fills"][tick]
        self.assertEqual(set(steady["what_if"].values()), {steady["shares"]})

    def test_quote_and_order_validation(self):
        q = simulate(12).quotes[0]
        for changes in ({"bid": float("nan")}, {"ask": float("inf")}, {"bid": q.ask + 1},
                        {"ask_size": 0}, {"time": q.time.replace(tzinfo=None)}):
            with self.assertRaises(ValueError):
                replace(q, **changes)
        for shares in (0, -500, 1250, 24_500, True, 500.0):
            with self.assertRaises(ValueError):
                run(simulate(1), shares, "buy", "twap", self.policy)
        for kwargs in ({"seed": -1}, {"seed": 0, "regime": "other"}):
            with self.assertRaises(ValueError):
                simulate(**kwargs)
        for side, name in (("both", "twap"), ("buy", "oracle")):
            with self.assertRaises(ValueError):
                run(simulate(19), 500, side, name, self.policy)

    def test_disjoint_release_splits(self):
        training = set(range(TRAIN_SESSIONS))
        seen = set(training)
        for row in self.benchmark["regimes"].values():
            seeds = set(range(row["first_seed"], row["last_seed"] + 1))
            self.assertEqual(len(seeds), self.benchmark["per_regime"])
            self.assertFalse(seeds & seen)
            seen.update(seeds)
        self.assertFalse(seen & set(DEMO_SEEDS))
        self.assertGreater(HOLDOUT_START, TRAIN_SESSIONS)

    def test_frozen_policy_can_be_refit(self):
        trained = Policy.from_dict(fit())
        self.assertEqual(self.policy.table, trained.table)
        for x, y in zip(self.policy.profile, trained.profile):
            self.assertAlmostEqual(x, y, places=12)

    def test_corrupt_policy_rejected(self):
        payload = json.loads((ASSETS / "policy.json").read_text())
        for field, value in (("volume_profile", [0] * STEPS), ("spec", {}), ("actions", [])):
            with self.assertRaises(ValueError):
                Policy.from_dict({**payload, field: value})
        bad = copy.deepcopy(payload)
        bad["actions"][-1][2][4] = 0
        with self.assertRaises(ValueError):
            Policy.from_dict(bad)

    def test_pairing_and_units(self):
        a = paired_savings([3, 4, 5], [2, 3, 4], 15, 50)
        self.assertEqual((a["mean_bps"], a["ci_low"], a["ci_high"], a["win_rate"]), (1, 1, 1, 1))
        self.assertEqual(paired_savings([0, 0], [0, 0], 1, 20)["tie_rate"], 1)
        with self.assertRaises(ValueError):
            paired_savings([2], [], 1)
        self.assertEqual(quantile([1, 2, 3, 4], .5), 2.5)

    def test_published_means_and_first_paths_reproduce(self):
        checked = evaluate(self.policy, count=3, repeats=20)
        for regime, release in self.benchmark["regimes"].items():
            for name, path in release["session_shortfall_bps"].items():
                self.assertEqual(path[:3], checked["regimes"][regime]["session_shortfall_bps"][name])
                self.assertAlmostEqual(fmean(path), release["policies"][name]["mean_bps"], places=5)
