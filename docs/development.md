# Development and release guide

## Local setup

Clone the repository or extract its source ZIP. Run the research and local-server commands from the project root with Python 3.11 or newer. A virtual environment is optional for the standard-library path.

```sh
python3 -m unittest discover -s tests -v
python3 -m execution_lab reproduce --out build
python3 -m execution_lab replay --regime shock --seed 91001 --out build/shock.json
```

To exercise an installed copy, create a virtual environment, activate it, run `python -m pip install .` and call `execution-lab` from a different directory. The wheel includes the policy, benchmark and UI templates. [Package configuration](../pyproject.toml)

## Verification

| Check | What it exercises |
| --- | --- |
| [Research tests](../tests/test_research.py) | Inventory conservation, final completion, side signs, exact flat-market fill costs, future-data isolation, quote sensitivities, refitting and paired holdouts. |
| [Data and I/O tests](../tests/test_io.py) | Quote round trips, malformed input, atomic file replacement, nanosecond boundary events and trading halts. |
| [Delivery tests](../tests/test_delivery.py) | Real HTTP request parsing over a connected socket pair, concurrent reads, response validation, hashes and parity between the dashboard’s 36 cases and Python replays. |
| [Documentation tests](../tests/test_docs.py) | Relative Markdown links, local diagram blocks, and the numerical example used in the README. |
| [Browser smoke test](../scripts/browser_smoke.py) | Scenario controls, keyboard slider, CSV export, benchmark navigation and a mobile-width check against a running service. |

GitHub Actions runs research checks on Python 3.11 and 3.13 and tests the installed package outside the source tree. The browser job runs on Ubuntu 24.04, waits for the container’s health response, then exercises the dashboard in Chromium. The Actions tab records the outcome for each commit. [CI definition](../.github/workflows/ci.yml)

## Rebuild and check a release

A rebuild writes three artifacts plus a manifest to `--out`. Each output is replaced atomically. The application reads the default policy and benchmark from `execution_lab/assets/`. To inspect a newly fitted policy without changing shipped assets, pass `--policy build/policy.json` to `replay`.

```python
import hashlib
import json
from pathlib import Path

build = Path("build")
manifest = json.loads((build / "SHA256.json").read_text())
for filename, expected in manifest.items():
    actual = hashlib.sha256((build / filename).read_bytes()).hexdigest()
    assert actual == expected, filename
```

To update the packaged release after a deliberate model change, reproduce into a fresh directory, review the new evaluation, copy the matching policy and benchmark into `execution_lab/assets/`, and replace the root `Execution-Lab.html` with the generated HTML. Run the suite again and record changes in the [changelog](../CHANGELOG.md). If a model decision changes, add an entry to the [decision log](decisions/README.md). The model fingerprint hashes canonical JSON content. File checksums hash the exact stored bytes. [Artifact identity](architecture.md#artifact-identity-and-serving)

## Run the HTTP service

The development command binds to loopback. Open http://127.0.0.1:8000 after starting it.

```sh
python3 -m execution_lab serve --port 8000
```

The container packages the same read-only WSGI application with a non-root Waitress process. The server dependency is pinned and its package hash is checked during the image build. [Dockerfile](../Dockerfile) · [Server dependency](../requirements-server.txt)

```sh
docker build -t execution-lab .
docker run --rm --read-only --cap-drop=ALL -p 127.0.0.1:8000:8000 execution-lab
```

In a second terminal, `curl http://127.0.0.1:8000/healthz` returns the release version and loaded policy fingerprint. To run the optional browser check locally, install `playwright==1.56.0` in a development environment, run `python -m playwright install chromium` and then `python scripts/browser_smoke.py` against the running server.

## GitHub Pages

The public demo deploys the tracked root `Execution-Lab.html` as `index.html`. It contains all data and UI assets needed for its 36 cases. GitHub Actions stages only that file for Pages. A change to the dashboard or the publishing workflow triggers deployment from `main`, and maintainers can rerun it using **Run workflow**. [Pages workflow](../.github/workflows/pages.yml) · [GitHub Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

## Regenerate the README figure

The figure uses the same Python replay as the walkthrough. Figure generation uses Matplotlib as an optional documentation dependency.

```sh
python3 -m execution_lab replay --regime shock --seed 91001 --side buy --shares 12000 --out build/order.json
python3 -m pip install matplotlib==3.10.0
python3 scripts/plot_replay.py build/order.json docs/assets/shock-replay.png
```

## Common issues

| Symptom | Check |
| --- | --- |
| A GitHub file page shows HTML source | Use the live demo, or choose **Download raw file** and open it in a browser. |
| The API URL fails on GitHub Pages | Start the local Python service. The hosted demo serves precomputed HTML. |
| The service rejects packaged assets on startup | Rebuild once and use the policy and benchmark from the same run. |
| A LOBSTER conversion reports stale or missing quotes | Check the archive pair, the ISO start offset, trading hours and whether all twelve intervals have coverage. |
| An external order finishes with a large final trade | Inspect inventory before the final step. Completion is mandatory, and the size of that child affects impact. |
