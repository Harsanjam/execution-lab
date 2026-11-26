# CLI and HTTP reference

Examples assume the project root and Python 3.11+. After installing the package, `execution-lab` is equivalent to `python3 -m execution_lab`. Run any command with `--help` for its argument list.

## CLI commands

| Command | Arguments and defaults | Output |
| --- | --- | --- |
| `reproduce` | `--out build` | Fits a policy, benchmarks it and writes `policy.json`, `benchmark.json`, `Execution-Lab.html` and `SHA256.json` into the directory. |
| `replay` | `--regime typical`, `--seed 91001`, `--side buy`, `--shares 12000`, optional `--policy PATH`, optional `--out PATH` | One JSON object with the market tape and all four strategies. Writes to stdout if no output path is given. |
| `replay --quotes PATH` | Same side, size, policy and output arguments. The input CSV takes the place of seed and regime. | Modeled execution on a local quote tape. |
| `import-lobster` | Required `--messages PATH`, `--book PATH`, `--start ISO_DATETIME` and `--out PATH` | Converts the chosen window to quote CSV using as-of sampling. |
| `serve` | `--port 8000`, valid range 1–65535 | Runs the dashboard and read-only API on `127.0.0.1`. |

[CLI implementation](../execution_lab/__main__.py) · [Historical import example](data.md)

## HTTP

| Method and route | Returns |
| --- | --- |
| `GET /` | Standalone dashboard HTML. The embedded cases work offline once downloaded. |
| `GET /healthz` | `status`, software `version` and loaded `policy_sha256`. |
| `GET /api/v1/replay` | Fresh synthetic replay. The optional parameters appear below. |
| `GET /api/v1/benchmark` | Frozen benchmark including each session score, aggregates, intervals, split definitions and model fingerprint. |

The local Python service supports `HEAD` on these routes with the corresponding content length and no response body. The public GitHub Pages demo serves the static dashboard. Use the local service for API calls and arbitrary seeds. [Service implementation](../execution_lab/service.py)

### Replay query parameters

| Name | Values | Default |
| --- | --- | --- |
| `regime` | `typical`, `thin`, `shock` | `typical` |
| `seed` | Integer from 0 to 2,147,483,647 | 91001 |
| `side` | `buy` or `sell` | `buy` |
| `shares` | 500–24,000 inclusive, in multiples of 500 | 12000 |

```sh
curl 'http://127.0.0.1:8000/api/v1/replay?regime=shock&seed=91001&side=buy&shares=12000'
```

### Replay response contract

| JSON field | Meaning |
| --- | --- |
| `schema`, `source`, `side`, `shares` | Schema version, source label, order side and quantity. |
| `policy_sha256`, `arrival_mid` | Model identity and initial midpoint shared by all strategies. |
| `market[]` | One row per decision with an ISO timestamp, midprice, spread in bp, bid size and ask size. |
| `strategies.{name}.fills[]` | Zero-based step, child shares, remaining shares after execution, fill price or null, and observed quote bucket. |
| `fills[].what_if` | Child shares when spread is halved or side-specific depth doubled. Doubling returns null when proposed depth exceeds the supported range. |
| `strategies.{name}.summary` | Share-weighted average fill, total shortfall, timing/spread/impact components, dollar cost and final child size. |

Strategy keys are `learned`, `twap`, `volume` and `liquidity`. Prices are in dollars per share. Cost fields ending in `_bps` are basis points relative to the arrival midprice. Full-precision arithmetic precedes rounding of the reported fields.

### Errors

| Status | Example |
| --- | --- |
| 400 | Invalid shares, unknown regime, repeated or unknown query parameter, or oversized replay query. |
| 404 | Unknown path. |
| 405 | Unsupported HTTP method. The `Allow` response header lists `GET, HEAD`. |

```json
{"error":"shares must be a multiple of 500"}
```

This response is returned for `/api/v1/replay?shares=501`. The replay API accepts at most four query fields and 250 characters in the raw query. File imports are local CLI operations.
