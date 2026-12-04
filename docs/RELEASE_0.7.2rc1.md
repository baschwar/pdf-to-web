# PDF to Web 0.7.2rc1

Windows testing candidate, December 4, 2026. This is a source release, not a
standalone Windows executable or a claim of Windows runtime acceptance.

## Included work

- PR #1's reading-order repair, reversible merges, reconstruction holds,
  source review status, page grouping/title recovery, block previews, and
  Preview/Export navigation corrections.
- PR #2's accessible horizontal table scrolling and preservation of native
  Gutenberg/WXR table output.
- The current pypdf Font import, compatible FastAPI/OpenTelemetry versions,
  and the fully constrained Python setup.
- Windows setup/launch batch scripts and `WINDOWS-START-HERE.md`.
- Explicit UTF-8 for the Node preview exchange, with a Windows-1252 locale
  regression test for accented characters, curly quotes and other Unicode text.

Source baseline: `f3d10f2d8838fc87fb601c1f23b25a8ec7fb398e`.
The release branch contains both PRs by ancestry. The candidate does not require
merging the draft PRs or changing main before Windows testing.

## Prerequisites

64-bit Python 3.12, Java 11+, and Poppler's `pdfinfo`/`pdftoppm` on PATH.
Node.js 20.19+ with npm is optional for WordPress Preview. Setup needs Internet
access to package registries. The release does not redistribute those system
runtimes or a Mac virtual environment.

The pinned Python dependencies are in `pyproject.toml` and
`requirements-tested.txt`. JavaScript dependencies use `package-lock.json`.
License and third-party notices are included in the source package and wheel.

## Verification

- Built the complete source ZIP from tracked files and extracted it outside the
  Git checkout into a path containing spaces and an accented character.
- Installed that extracted source in a new Python 3.12.16 virtual environment
  with the checked-in constraints, and installed the locked npm packages.
- All 642 tests passed in 31.967 seconds, with no skips, failures or errors.
  The suite includes the new Windows-1252 locale/Unicode regression.
- Package metadata and runtime both report `0.7.2rc1`. `pip check` and all seven
  dependency doctor checks pass.
- Actual Java extraction and Poppler source rendering succeeded on a synthetic
  PDF in the extracted release. A table fixture passed semantic equivalence and
  validation across HTML, generic/WSUWP Gutenberg, WXR and both preview conversions.
- Built the platform-independent Python wheel and source distribution. Checked
  wheel metadata, table/reading-order/preview assets and license files.
- Verified ZIP entry paths, required setup/launch/guide/lock files, and omission
  of virtual environments, node_modules and Git metadata.
- Checked batch branch targets statically. Windows batch execution is pending.
- Windows amd64 CPython 3.12 binary-only dependency downloads resolve, including
  Pydantic Core and Colorama. This is not execution on Windows.

The source-archive test was corrected to recognize prerelease versions and the
expected `commit unknown` fallback when Git metadata is absent. Final documentation
updates do not change the runtime/test files verified above.

## Pending acceptance

Actual Windows setup/launch/file-picker/quit behavior, browser/mobile layout and
400% zoom, keyboard table scrolling and dynamic hints, human screen-reader
review, and production WSU WordPress/theme/plugin validation remain pending.
The source archive contains automated tests but no private user PDFs/projects.

No table-to-heading/list conversion is included. No user's running Mac app or
WordPress page is installed, restarted or modified by this publication.
