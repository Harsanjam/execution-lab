import csv
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from execution_lab.__main__ import main
from execution_lab.lobster import from_lobster, quote_csv
from execution_lab.market import STEPS, read_quotes, simulate
from execution_lab.report import atomic_write


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.csv = self.base / "quotes.csv"
        self.messages, self.book = self.base / "messages.csv", self.base / "book.csv"
        self.start = "2012-06-21T10:00:00-04:00"

    def fixture(self, edits=None):
        events, books = [], []
        for i in range(STEPS):
            for suffix, ask in ((".000000000", 1_000_100 + 100 * i), (".000000001", 1_000_110 + 100 * i)):
                events.append([str(36_000 + i * 300) + suffix, "1", "1", "100", "1000000", "1"])
                books.append([ask, 4200, ask - 200, 4000])
        if edits:
            edits(events, books)
        for path, data in ((self.messages, events), (self.book, books)):
            with path.open("w", newline="") as f:
                csv.writer(f).writerows(data)

    def test_quote_csv_round_trip_and_cli(self):
        source = simulate(17, "thin")
        self.csv.write_bytes(quote_csv(source))
        self.assertEqual(read_quotes(self.csv).quotes, source.quotes)
        out = self.base / "out.json"
        main(["replay", "--quotes", str(self.csv), "--side", "sell", "--out", str(out)])
        r = json.loads(out.read_text())
        self.assertEqual(r["side"], "sell")
        self.assertEqual(r["source"], "csv/quotes.csv")

    def test_tape_shape_and_csv_errors(self):
        original = quote_csv(simulate(13)).decode().splitlines()
        for variant in (original[:-1], original + original[-1:], original[:1] + original[:0:-1],
                        ["a,b"] + original[1:], [original[0]+",ask"]+original[1:],
                        original[:1] + ["2001-01-01,1,2,4"] + original[2:]):
            self.csv.write_text("\n".join(variant))
            with self.assertRaises(ValueError):
                read_quotes(self.csv)

    def test_replay_cannot_overwrite_its_own_input(self):
        content = quote_csv(simulate(19))
        self.csv.write_bytes(content)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exitinfo:
            main(["replay", "--quotes", str(self.csv), "--out", str(self.csv)])
        self.assertEqual(exitinfo.exception.code, 2)
        self.assertEqual(self.csv.read_bytes(), content)

    def test_lobster_nanosecond_asof_and_cli(self):
        self.fixture()
        main(["import-lobster", "--messages", str(self.messages), "--book", str(self.book),
              "--start", self.start, "--out", str(self.csv)])
        tape = read_quotes(self.csv)
        for i, q in enumerate(tape.quotes):
            self.assertEqual(q.ask, (1_000_100 + 100*i)/10_000)
            self.assertEqual((q.bid_size, q.ask_size), (4000, 4200))

    def test_lobster_halt_rejected_and_resume_allowed(self):
        def halt(events, books):
            events[1][1], events[1][4] = "7", "-1"
        self.fixture(halt)
        with self.assertRaisesRegex(ValueError, "halted"):
            from_lobster(self.messages, self.book, self.start)

        def resume(events, books):
            halt(events, books)
            events[2][1], events[2][4] = "7", "1"
        self.fixture(resume)
        self.assertEqual(len(from_lobster(self.messages, self.book, self.start).quotes), STEPS)

    def test_lobster_incomplete_or_misaligned_input(self):
        def truncated_book(events, books):
            del books[-2:]

        def unordered(events, books):
            events[4][0] = "1"

        def malformed(events, books):
            events[2][0] = "nan"

        for edit in (truncated_book, unordered, malformed):
            self.fixture(edit)
            with self.assertRaises(ValueError):
                from_lobster(self.messages, self.book, self.start)
        self.fixture()
        with self.assertRaises(ValueError):
            from_lobster(self.messages, self.book, "2012-06-21T10:00:00")
        with self.assertRaises(ValueError):
            from_lobster(self.messages, self.book, "2012-06-21T12:00:00-04:00")

    def test_last_good_output_survives_failed_replacement(self):
        self.csv.write_bytes(b"original")
        with patch("execution_lab.report.os.replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                atomic_write(self.csv, b"new bytes")
        self.assertEqual(self.csv.read_bytes(), b"original")
        self.assertEqual(list(self.base.iterdir()), [self.csv])
