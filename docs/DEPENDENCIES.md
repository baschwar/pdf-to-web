# Tested Python dependency set

Use a dedicated Python 3.12 virtual environment. The direct runtime and test
dependencies are pinned in `pyproject.toml`. `requirements-tested.txt` records
the resolved dependency versions, including a constraint for Click's Windows-only
Colorama dependency. It is a constraints file, not an application installer.

Install from the repository root:

```sh
python -m pip install -c requirements-tested.txt -e ".[test]"
python -m pip check
python -m unittest discover -s tests -v
```

Use the virtual environment's Python. On Windows, if PowerShell activation is
unavailable, run `.venv\Scripts\python.exe` in place of `python`; changing the
machine's execution policy is not needed for these commands. Run the existing
Windows `.bat` launcher after setup. Do not copy a Mac virtual environment or
`node_modules` to Windows; install the dependencies on that computer.

For the optional WordPress Preview, run `npm ci --ignore-scripts` with Node.js
20.19 or newer. Java 11+ and Poppler's `pdfinfo`/`pdftoppm` must be installed
separately and on PATH. `pdf-to-web doctor` checks those prerequisites.

## Direct versions

| Package | Tested version | Purpose |
| --- | --- | --- |
| FastAPI | 0.165.1 | Local application routes |
| Uvicorn | 0.34.3 | Local server |
| OpenDataLoader PDF | 2.5.24 | PDF extraction |
| pypdf | 6.21.4 | PDF assets and source geometry |
| OpenTelemetry API | 1.45.1 | Compatible FastAPI telemetry dependency |
| HTTPX (test extra) | 0.28.1 | Automated request tests |

The constrained resolver selected Starlette 1.10.0 and Pydantic 2.14.4; the
remaining resolved versions are in `requirements-tested.txt`.

## Why these versions

pypdf still supplies the font metrics used for source outlines, but moved the
internal Font class to `pypdf.generic._font`. The app now imports it from that
location. Glyph mapping, CID width checks, conservative handling of missing
metrics and saved source-region behavior stay intact. Because this is an
internal API, test source geometry explicitly on future upgrades. There is no
requirement to move to pypdf 7 to repair this import.

FastAPI 0.165.1 calls OpenTelemetry's logger factory with positional arguments.
OpenTelemetry 1.46.0 makes those parameters keyword-only, causing requests to
raise TypeError. Pinning OpenTelemetry API to 1.45.1 keeps the compatible call
signature while using FastAPI 0.165.1. This does not change application routes
or stored data. The direct pin protects ordinary package installs as well as
installs that use the full constraints file.

## Verification and future upgrades

On December 4, 2026, a new Linux Python 3.12.16 virtual environment installed
the project with the constraints file. `pip check` reported no broken
requirements. All 641 tests passed with no skips or diagnostic import patches,
including all 15 source-geometry tests and real FastAPI request tests. Actual
Java extraction, source-page rendering and cross-format export validation are
recorded in `TABLE_SCROLL_TEST_RESULTS.md`.

A separate binary-only download resolved all runtime/test dependencies for
Windows amd64 CPython 3.12, including Pydantic Core's Windows wheel and Colorama.
This confirms package availability, not Windows runtime/hardware acceptance.
macOS/Windows, other Python versions, production WordPress and human VoiceOver
checks remain distinct acceptance tasks.

For a future upgrade, change the direct pins deliberately, resolve dependencies
in a new environment, update the constraints file from that environment, run
`pip check` and the full suite, and exercise actual extraction and export
validation. Check Windows binary availability again. Do not refresh constraints
from a shared environment containing unrelated applications or private paths.
