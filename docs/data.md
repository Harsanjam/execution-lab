# Data and historical replay

The common input is a sequence of twelve best-bid and best-ask snapshots spaced exactly five minutes apart. The engine accepts one session at a time. Synthetic, CSV and LOBSTER inputs ultimately produce the same immutable quote type. [Data model](../execution_lab/market.py)

## Quote CSV contract

| Field | Format and validation | Example |
| --- | --- | --- |
| `timestamp` | ISO 8601 with an explicit UTC offset. Times must increase in five-minute increments. | `2025-01-06T14:30:00+00:00` |
| `bid`, `ask` | Finite prices in [0.000001, 100000000]. Bid may equal ask. The spread must be at most 1,000 bp. | `99.99`, `100.01` |
| `bid_size`, `ask_size` | Integers in [1, 1,000,000,000] shares. | `10000`, `12000` |

Use all five distinct headers in any order. Extra fields, missing rows, crossed quotes and naive timestamps produce a validation error. A buy uses ask size for its cost calculation. A sell uses bid size.

```sh
python3 -m execution_lab replay --quotes examples/synthetic-quotes.csv --shares 12000 --side buy --out build/from-csv.json
```

The [included CSV](../examples/synthetic-quotes.csv) is the generated typical session for seed 91001. Imported tapes carry a `csv/<filename>` source label. The frozen volume schedule does not need a realized-volume column.

## Convert a LOBSTER sample

Download and extract a matching message file and order-book file for the same instrument, date, window and depth level. Put them in a local `data/` directory or supply another path. The repository includes a synthetic fixture and converter tests. The historical samples are available from their publisher. [LOBSTER sample downloads](https://php.lobsterdata.com/info/DataSamples.php) · [Official field definitions](https://php.lobsterdata.com/info/DataStructure.php)

```sh
python3 -m execution_lab import-lobster \
  --messages data/AAPL_2012-06-21_34200000_57600000_message_1.csv \
  --book data/AAPL_2012-06-21_34200000_57600000_orderbook_1.csv \
  --start 2012-06-21T10:00:00-04:00 --out build/aapl-quotes.csv

python3 -m execution_lab replay --quotes build/aapl-quotes.csv \
  --side buy --shares 6000 --out build/aapl-order.json
```

The adapter walks the two files in lockstep, using the first level of depth. It reads a message timestamp in decimal seconds after local midnight and rescales LOBSTER prices by 10,000. For each decision it takes the last book state **at or before** the timestamp. Events at exactly the boundary retain file order. An update one nanosecond later belongs to a later decision.

The converter rejects missing coverage, out-of-order events, malformed pairs in the sampled prefix, a book older than five minutes, and decisions falling during a trading halt. The time window must fit inside one exchange day. Standard LOBSTER filenames enable additional checks on symbol, date, time range and depth level. Time conversion uses `America/New_York` from the operating system’s time-zone database. Install the optional `tzdata` Python package on systems without that database. [Converter](../execution_lab/lobster.py) · [Boundary and halt tests](../tests/test_io.py)

## Interpreting a historical replay

The file provides observed quotes. The original policy and volume profile still come from synthetic training. Each hypothetical trade uses the same six-basis-point impact assumption and the displayed depth for its side. Observed exchange executions and actual child-order fills would be needed to validate the fill model.
