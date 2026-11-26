import argparse
import hashlib
import sys
from pathlib import Path
from wsgiref.simple_server import make_server

from .engine import replay
from .evaluation import evaluate
from .market import REGIMES, SIDES, read_quotes, simulate
from .policy import Policy, canonical, fit
from .report import ASSETS, atomic_write, dashboard


def reproduce(directory):
    policy_data = fit()
    policy = Policy.from_dict(policy_data)
    benchmark = evaluate(policy)
    generated = {
        "policy.json": canonical(policy_data) + b"\n",
        "benchmark.json": canonical(benchmark) + b"\n",
        "Execution-Lab.html": dashboard(policy, benchmark),
    }
    for name, data in generated.items():
        atomic_write(directory / name, data)
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in generated.items()}
    atomic_write(directory / "SHA256.json", canonical(manifest) + b"\n")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m execution_lab", description="Order execution research workbench")
    subs = parser.add_subparsers(dest="command", required=True)
    build = subs.add_parser("reproduce", help="train, benchmark and rebuild the dashboard")
    build.add_argument("--out", type=Path, default=Path("build"))
    order = subs.add_parser("replay", help="write a full decision and fill ledger as JSON")
    inputs = order.add_mutually_exclusive_group()
    inputs.add_argument("--quotes", type=Path, help="use a five-minute top-of-book CSV")
    inputs.add_argument("--regime", choices=REGIMES)
    order.add_argument("--seed", type=int, help="synthetic session seed, default 91001")
    order.add_argument("--side", choices=SIDES, default="buy")
    order.add_argument("--shares", type=int, default=12_000)
    order.add_argument("--policy", type=Path, default=ASSETS / "policy.json")
    order.add_argument("--out", type=Path, help="output file; defaults to stdout")
    serve = subs.add_parser("serve", help="serve the dashboard and JSON API on loopback for local use")
    serve.add_argument("--port", type=int, default=8000)
    convert = subs.add_parser("import-lobster", help="sample a local NASDAQ LOBSTER message/book pair")
    convert.add_argument("--messages", required=True, type=Path)
    convert.add_argument("--book", required=True, type=Path)
    convert.add_argument("--start", required=True, help="ISO 8601 start with offset")
    convert.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "reproduce":
            for name, digest in reproduce(args.out).items():
                print(f"{digest}  {name}")
        elif args.command == "replay":
            if args.quotes and args.seed is not None:
                raise ValueError("--seed is only used with synthetic input")
            if args.out and (args.out.resolve() == args.policy.resolve() or
                             (args.quotes and args.out.resolve() == args.quotes.resolve())):
                raise ValueError("output must not overwrite an input")
            tape = read_quotes(args.quotes) if args.quotes else simulate(
                91_001 if args.seed is None else args.seed, args.regime or "typical")
            data = canonical(replay(tape, args.shares, args.side, Policy.load(args.policy))) + b"\n"
            if args.out:
                atomic_write(args.out, data)
            else:
                sys.stdout.write(data.decode())
        elif args.command == "import-lobster":
            from .lobster import from_lobster, quote_csv
            if args.out.resolve() in {args.messages.resolve(), args.book.resolve()}:
                raise ValueError("output must not overwrite an input")
            atomic_write(args.out, quote_csv(from_lobster(args.messages, args.book, args.start)))
        elif args.command == "serve":
            from .service import create_app
            if not 1 <= args.port <= 65535:
                raise ValueError("port must be in [1, 65535]")
            with make_server("127.0.0.1", args.port, create_app()) as server:
                print(f"Execution Lab at http://127.0.0.1:{args.port}", flush=True)
                server.serve_forever()
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Execution Lab: {exc}\n")
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
