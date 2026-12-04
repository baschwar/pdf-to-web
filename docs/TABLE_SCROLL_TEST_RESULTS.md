# Table scrolling and development checkpoint tests

Date: December 4, 2026. Source baseline: PR #1, `43b9aae`.
Tested table implementation: local `92aa239`, published as `249c586`.
Those commits have identical source trees. PR #2 targets PR #1's branch.

## Scope and environment

Tests ran on Linux using disposable synthetic projects and PDFs, not the user's
Mac checkout, local project, WordPress page or private source documents.
Python 3.12.16, Java 21, OpenDataLoader 2.5.24, FastAPI 0.115.12,
HTTPX 0.28.1, pypdf 6.21.4, Node 24.22.3 and the locked npm dependencies.
All seven `pdf-to-web doctor` checks passed, including Java, PDF rendering and
WordPress Preview. No Windows host was available.

## Automated suite

641 tests ran, 634 passed, three failed and four errored. No tests were skipped.
The unchanged baseline also has the same seven source-geometry failures/errors.
All six added table-display tests passed. This is not a clean full-suite pass.

The following groups are subsets of the suite, not additional test counts:

| Coverage | Passing tests | What this establishes |
| --- | ---: | --- |
| Reading order and merge | 27 | Reordering, merge/unmerge planning, stale request rejection and route behavior |
| Review state and approvals | 34 | Persistence, Save & Approve, top actions, async state and Undo |
| Manual reconstruction | 7 | Reversible holds, restoration and publication blocking |
| Output pages, grouping and titles | 62 | Page assignments, grouping, title recovery, metadata and persistence |
| Preview and navigation | 25 | Rendering, native conversion and preview/navigation route behavior |
| Publication, exports and media | 64 | Export validation, native Gutenberg/WXR, media routing and content preservation |
| Table display additions | 6 | Header scopes, captions, spans, excluded data inspection, self-contained assets and unchanged saved state/native blocks |
| Quit lifecycle | 8 | Server lifecycle and quit guards at the API level |

Browser layout and interactions are not established by those route/serialization
tests. JavaScript syntax, Python compilation and whitespace checks passed.

## Actual extraction and export smoke tests

A generated one-page PDF was processed through the real local Java extraction
engine, without mocked extraction. Normalization produced five blocks. Poppler
rendered a source-page PNG. After synthetic fixture approvals, Markdown, HTML,
Gutenberg, WXR and ancillary reports/media packages were generated.

The project export validator returned PASS, with no reported errors, for semantic
HTML, generic Gutenberg, WSUWP Gutenberg, WXR, generic WordPress Preview and WSUWP
WordPress Preview. Cross-format semantic-equivalence checks passed.

A synthetic rubric with six columns and eight category rows (40 descriptions)
was then added to the disposable project. The same six format/conversion checks
and semantic-equivalence checks passed, including row and column headers.
This checks export content and structure, not visual mobile layout or clinical
correctness. No real project was approved by these fixture helpers.

## Existing dependency problems

1. The source geometry code imports a private pypdf Font API and calls
   `get_text_width`. pypdf 6.21.4, allowed by the current dependency range, does
   not provide that API. The same seven tests fail on the unchanged baseline.
   The remaining failures concern source text bounding boxes, recovered title
   positioning and CID font widths. Dependency/API compatibility should be
   addressed before claiming that a clean Windows installation is validated.
2. A fresh dependency resolution selected FastAPI 0.165.1 and encountered an
   OpenTelemetry logger API mismatch in the test environment. The reported suite
   used FastAPI 0.115.12 and HTTPX 0.28.1. An installation constraint or compatible
   dependency set needs separate verification. No project dependency constraints
   were changed in the table implementation.

## Checks still pending

- Browser layout at 320 CSS pixels and actual 400% browser zoom.
- Native keyboard scrolling, visible focus and Tab exit from the scroll area.
- Overflow hint changes when resizing, switching pages or saving in place.
- Human VoiceOver and Windows screen-reader review.
- Windows installation, file pickers, folder opening, launch and quit behavior.
- WordPress import/open/save/reopen and destination theme table overflow.
- Real-PDF/user-project acceptance beyond the synthetic fixtures.

The connected browser could not reach the disposable test server, so no browser
or screenshot acceptance is claimed. Existing local work and PR #1 were not
changed, merged or released.
