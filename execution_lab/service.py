"""Read-only WSGI application for independent, repeatable research replays."""

from http import HTTPStatus
from urllib.parse import parse_qs

from . import __version__
from .engine import replay
from .market import simulate
from .policy import canonical
from .report import dashboard, load_release


def create_app():
    policy, benchmark = load_release()
    page = dashboard(policy, benchmark)
    benchmark_bytes = canonical(benchmark)
    allowed = {"regime", "seed", "side", "shares"}

    def application(environ, start_response):
        path = environ.get("PATH_INFO", "")
        method = environ.get("REQUEST_METHOD", "GET")
        status, mime, extras = HTTPStatus.OK, "application/json; charset=utf-8", []
        if method not in ("GET", "HEAD"):
            status, content = HTTPStatus.METHOD_NOT_ALLOWED, canonical({"error": "method not allowed"})
            extras.append(("Allow", "GET, HEAD"))
        elif path == "/":
            mime, content = "text/html; charset=utf-8", page
        elif path == "/healthz":
            content = canonical({"status": "ok", "version": __version__, "policy_sha256": policy.identity})
        elif path == "/api/v1/benchmark":
            content = benchmark_bytes
        elif path == "/api/v1/replay":
            try:
                raw = environ.get("QUERY_STRING", "")
                if len(raw) > 250:
                    raise ValueError("query too long")
                args = parse_qs(raw, strict_parsing=True, keep_blank_values=True, max_num_fields=4)
                if args.keys() - allowed or any(len(v) != 1 for v in args.values()):
                    raise ValueError("unknown or duplicate replay parameter")
                q = {k: v[0] for k, v in args.items()}
                tape = simulate(int(q.get("seed", 91001)), q.get("regime", "typical"))
                result = replay(tape, int(q.get("shares", 12000)), q.get("side", "buy"), policy)
                content = canonical(result)
            except ValueError as exc:
                status, content = HTTPStatus.BAD_REQUEST, canonical({"error": str(exc)})
        else:
            status, content = HTTPStatus.NOT_FOUND, canonical({"error": "route not found"})
        headers = [
            ("Content-Type", mime), ("Content-Length", str(len(content))),
            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
            ("Cache-Control", "no-cache"), *extras,
        ]
        start_response(f"{status.value} {status.phrase}", headers)
        return [] if method == "HEAD" else [content]

    return application
