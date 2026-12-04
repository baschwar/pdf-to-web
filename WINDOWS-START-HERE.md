# PDF to Web 0.7.2rc1: Windows testing

This testing release includes reading-order repair and reversible merges, manual
reconstruction holds, page grouping and titles, Preview/Export fixes, horizontal
table scrolling, and the compatible Python dependency set. It is a source
package with setup/launch scripts, not a standalone Windows executable.

## Install these prerequisites first

| Requirement | Version and check |
| --- | --- |
| Windows | 64-bit Windows with permission to install the prerequisites |
| Python | 64-bit Python 3.12, including the Python launcher; check `py -3.12 --version` |
| Java | Java 11 or newer; Java 21 was tested on Linux; check `java -version` |
| Poppler | Its executable directory must be on PATH; check `where.exe pdfinfo` and `where.exe pdftoppm` |
| Node.js and npm | Optional, needed for WordPress Preview; Node 20.19 or newer; check `node --version` and `npm.cmd --version` |
| Browser | A current desktop browser, such as Edge or Chrome |
| Internet | Needed during setup to download Python packages and optional preview packages |

Use the official Python and Java distributions or your organization's software
catalog. Install Poppler through an approved package source. Python packages and
the JavaScript preview dependencies install through the setup script. Git,
WordPress, Docker, Ollama and an AI API key are not needed for basic testing.

## Set up and launch

1. Download the ZIP and choose Extract All. Use a fresh, writable local folder,
   such as a folder under your user profile. Open the extracted folder containing
   this guide, `pyproject.toml` and the `.bat` files. Do not run from inside the ZIP.
2. Double-click **Setup PDF to Web.bat**. It checks prerequisites, creates the
   local `.venv`, installs the constrained Python/test dependencies, optionally
   installs WordPress Preview dependencies, and runs the dependency doctor.
3. When setup succeeds, double-click **Launch PDF to Web.bat**. Leave its
   command window open while using the app. The application should open your
   browser at a local `127.0.0.1` address.
4. Confirm **v0.7.2rc1** in the app footer. Use **Quit PDF to Web** when finished.

The source ZIP has no Git checkout, so the footer may say `commit unknown`.
Report the release version; this does not prevent installation or conversion.

Java and Poppler must be available in the newly opened command window. After
changing PATH or installing prerequisites, close and reopen setup. The script
does not install system software or change PowerShell execution policy.
Do not copy a Mac `.venv` or `node_modules` folder into this release.

If Node.js is absent, setup can finish with WordPress Preview unavailable. Choose
Semantic HTML in Preview. Install Node.js/npm and rerun setup to add WordPress
Preview later. No WordPress sign-in is required for either local preview.

For manual setup, open PowerShell in the extracted folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-tested.txt -e ".[test]"
.\.venv\Scripts\python.exe -m pip check
npm.cmd ci --ignore-scripts
.\.venv\Scripts\pdf-to-web.exe doctor
```

Omit the npm command if you are not testing WordPress Preview. The Python
commands do not require activating the virtual environment.

## Test with copies of documents and projects

| Test | Expected result |
| --- | --- |
| Create a project from a PDF | Import, extraction, source preview and review work |
| Open an existing project copy | Saved content, reviews, exclusions and page arrangements remain intact |
| Repair reading order | Changes survive reopening; Undo restores the previous order |
| Merge and unmerge | Supported text/lists retain their content, formatting and numbering |
| Save & Approve | Changes save together; invalid alternatives retain drafts and explain the problem |
| Manual reconstruction | A hold blocks publication; reversing it restores the retained state |
| Arrange Pages | Grouping, assignments, custom titles and slugs persist |
| Preview and Export | Switching modes/pages, expanding/restoring and Continue to Export work |
| Wide tables | Cell text wraps; only the table scrolls horizontally; headers/data stay associated |
| Keyboard and zoom | Tab reaches an overflowing table, arrow keys scroll, Tab exits; check 400% zoom |
| Windows file handling | Folder selection, Open source PDF and Open output folder work |
| Filenames and text | Spaces/accented characters, curly quotes and dashes survive previews/exports |
| Quit and reopen | Saved work survives; unsaved edits receive a prompt |

To run the automated suite, use PowerShell in the extracted folder:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Report the release version, Windows version, Python version, browser, steps,
expected result and actual result. Include the full error text or a screenshot.
Report whether it happened with a newly imported PDF or an existing project copy.

## Verification boundary

The preceding dependency-fix build passed all 641 tests in a fresh Linux Python
3.12 environment, plus real extraction/rendering and cross-format export checks.
Windows amd64 Python 3.12 dependency wheels resolve. The release verification
record is in `docs/RELEASE_0.7.2rc1.md`.

Actual Windows execution and the setup script, browser/mobile layout, human
screen-reader review and production WordPress theme/plugin behavior still need
testing. Table-to-heading/list conversion is not included in this release.
