from review_helpers import approve_publication_fixture
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from pdf_to_web import __version__

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

from pdf_to_web.project import create_project, load_project
from pdf_to_web.review_state import original_path
from pdf_to_web.web import (
    CSRF_HEADER,
    WebAppConfig,
    _display_project_path,
    _source_regions,
    create_app,
    is_allowed_host,
    is_allowed_origin,
    open_browser_when_ready,
    safe_project_file,
    static_path,
)
from pdf_to_web.wordpress_preview import WordPressPreview


@unittest.skipIf(TestClient is None, "FastAPI test dependencies are not installed")
class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name) / "project"
        state = create_project(self.project, "Web fixture")
        (self.project / "source" / "original.pdf").write_bytes(b"%PDF-1.4\n%%EOF")
        state["source"].update({"path": "source/original.pdf", "original_filename": "fixture.pdf", "page_count": 2, "classification": "TEXT PDF"})
        state["extraction"].update({"status": "complete", "use_struct_tree": False})
        from pdf_to_web.project import save_project
        save_project(self.project, state)
        document = {
            "schema_version": "pdf-to-web-normalized-v1",
            "metadata": {"title": "Web fixture", "page_count": 2},
            "review": {"status": "review_ready", "issues": [], "complex_visuals": []},
            "blocks": [
                {"id": "h", "type": "heading", "level": 1, "content": "Web fixture", "provenance": {"source_page": 1}},
                {"id": "p1", "type": "paragraph", "content": "Original one", "provenance": {"source_page": 1}},
                {"id": "p2", "type": "paragraph", "content": "Original two", "provenance": {"source_page": 2}},
            ],
        }
        path = original_path(self.project)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document), encoding="utf-8")
        self.config = WebAppConfig(project=self.project, recent_projects=(self.project,), projects_root=Path(self.tmp.name) / "projects", recent_store=Path(self.tmp.name) / "recent.json", port=54321, bootstrap_token="bootstrap", session_token="session", csrf_token="csrf")
        self.client = TestClient(create_app(self.config), base_url="http://127.0.0.1:54321")

    def bootstrap(self):
        response = self.client.get("/bootstrap/bootstrap", follow_redirects=False)
        self.assertEqual(response.status_code, 303)

    def headers(self):
        return {"origin": "http://127.0.0.1:54321", CSRF_HEADER: "csrf"}

    def test_output_pages_routes_use_session_csrf_and_persistent_undo(self):
        self.assertEqual(self.client.get('/output-pages').status_code, 401)
        self.bootstrap()
        response = self.client.get('/output-pages')
        self.assertEqual(response.status_code, 200)
        self.assertIn('<h1>Arrange Pages</h1>', response.text)
        from pdf_to_web.review_state import ensure_review_document
        from pdf_to_web.output_pages import pages
        p = pages(ensure_review_document(self.project))[0]
        denied = self.client.post('/api/output-pages/create', json={'title': 'Denied'})
        self.assertEqual(denied.status_code, 403)
        saved = self.client.post('/api/output-pages/metadata', headers=self.headers(), json={'page_id': p['id'], 'title': 'Renamed', 'slug': 'renamed'})
        self.assertEqual(saved.status_code, 200)
        preview = self.client.get('/output-preview/renamed.html')
        self.assertIn('<title>Renamed</title>', preview.text)
        self.assertEqual(self.client.get('/output-preview/absent.html').status_code, 404)
        approve_publication_fixture(self.project)
        exported = self.client.post('/api/output-pages/export', headers=self.headers(), json={})
        self.assertEqual(exported.status_code, 200, exported.text)
        for file in exported.json()['downloads']:
            self.assertEqual(self.client.get(file['url']).status_code, 200)
        self.client.post('/api/output-pages/undo', headers=self.headers(), json={'page_id': p['id']})
        self.assertEqual(pages(ensure_review_document(self.project))[0]['title'], 'Web fixture')

    def test_list_source_regions_use_item_boxes(self):
        block = {
            "type": "list",
            "provenance": {"source_page": 4, "bounding_box": [54, 466, 473, 739]},
            "children": [
                {"type": "list_item", "provenance": {"source_page": 4, "bounding_box": [54, 700, 473, 739]}},
                {"type": "list_item", "provenance": {"source_page": 4, "bounding_box": [54, 466, 336, 477]}},
            ],
        }
        self.assertEqual(_source_regions(block), [[54, 700, 473, 739], [54, 466, 336, 477]])

    def test_list_source_regions_include_nested_items(self):
        block = {
            "type": "list",
            "provenance": {"source_page": 1, "bounding_box": [54, 500, 500, 700]},
            "children": [{"type": "list_item", "provenance": {"source_page": 1, "bounding_box": [54, 680, 400, 700]}, "children": [
                {"type": "list", "provenance": {"source_page": 1}, "children": [
                    {"type": "list_item", "provenance": {"source_page": 1, "bounding_box": [90, 640, 400, 655]}}
                ]}
            ]}],
        }
        self.assertEqual(_source_regions(block), [[54, 680, 400, 700], [90, 640, 400, 655]])

    def test_startup_bootstrap_and_pages(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 401)
        self.bootstrap()
        self.assertEqual(self.client.cookies.get("pdf_to_web_session"), "session")
        self.assertEqual(self.client.get("/bootstrap/bootstrap").status_code, 403)
        for route, heading in (("/", "Projects"), ("/document", "Document"), ("/structure", "Structure"), ("/accessibility", "Accessibility"), ("/output-pages", "Arrange Pages"), ("/preview", "Preview"), ("/export", "Export")):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f"<h1>{heading}</h1>", response.text)
            self.assertIn("PDF to Web v", response.text)
            # Source releases have no .git directory and may use an rc version.
            self.assertRegex(response.text, rf"PDF to Web v{re.escape(__version__)} · commit (?:[0-9a-f]{{12}}|unknown)")
            self.assertEqual(response.text.count('id="back-to-top"'), 1)
            self.assertIn('id="app-top" tabindex="-1"', response.text)
            self.assertIn('Back to top</button>', response.text)
        self.assertIn('name="wrap_in_section"', self.client.get("/export").text)
        self.assertIn('No included images', self.client.get("/export").text)
        self.assertNotIn('id="media-mapping-form"', self.client.get("/export").text)
        self.assertNotIn('id="media-wxr-form"', self.client.get("/export").text)
        export_screen = self.client.get('/export').text
        self.assertLess(export_screen.index('id="readiness-heading"'), export_screen.index('id="export-form"'))
        placeholder = self.client.get("/api/preview/MEDIA_URL_REQUIRED")
        self.assertEqual(placeholder.status_code, 200)
        self.assertEqual(placeholder.headers["content-type"], "image/svg+xml")

        source = self.client.get("/source.pdf")
        self.assertEqual(source.status_code, 200)
        self.assertIn("inline", source.headers["content-disposition"])
        self.assertIn("fixture.pdf", source.headers["content-disposition"])
        self.assertEqual(source.headers["cache-control"], "private, no-store")

    def test_media_preparation_without_content_export_persists_prefix_and_undo(self):
        import csv
        import zipfile
        from pdf_to_web.review_state import ensure_review_document
        self.bootstrap()
        document = json.loads(original_path(self.project).read_text())
        document['blocks'].append({'id': 'image', 'type': 'image', 'src': 'images/imageFile2.png', 'alt': 'Registration screen'})
        original_path(self.project).write_text(json.dumps(document))
        source = self.project / 'extraction/raw/images/imageFile2.png'
        source.write_bytes(b'synthetic-image')
        denied = self.client.post('/api/media-export', json={'image_prefix': 'citi-training-'})
        self.assertEqual(denied.status_code, 403)
        result = self.client.post('/api/media-export', headers=self.headers(), json={'image_prefix': 'citi-training-'})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()['media']['copied_assets'], 1)
        self.assertEqual(len(result.json()['downloads']), 2)
        for download in result.json()['downloads']:
            self.assertEqual(self.client.get(download['url']).status_code, 200)
        with zipfile.ZipFile(self.project / 'output/wordpress/media-upload.zip') as archive:
            self.assertEqual(archive.namelist(), ['citi-training-image1.png'])
            self.assertEqual(archive.read('citi-training-image1.png'), source.read_bytes())
        with (self.project / 'output/wordpress/reports/media-mapping.csv').open() as stream:
            row = next(csv.DictReader(stream))
        self.assertEqual(row['block_id'], 'image')
        self.assertEqual(row['asset_filename'], 'citi-training-image1.png')
        self.assertFalse(list((self.project / 'output/wordpress/blocks').glob('*.html')))
        self.assertEqual(ensure_review_document(self.project)['media_export']['image_prefix'], 'citi-training-')
        self.assertIn('value="citi-training-"', self.client.get('/export').text)
        response = self.client.post('/api/media-export/undo', headers=self.headers(), json={})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn('media_export', ensure_review_document(self.project))

    def test_invalid_image_prefix_does_not_change_review_or_outputs(self):
        from pdf_to_web.review_state import ensure_review_document, review_path
        self.bootstrap()
        ensure_review_document(self.project)
        before = review_path(self.project).read_bytes()
        for prefix in ('../bad', '', 'a/b', '<unsafe>', 'a' * 81):
            response = self.client.post('/api/media-export', headers=self.headers(), json={'image_prefix': prefix})
            self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(review_path(self.project).read_bytes(), before)
        self.assertFalse((self.project / 'output/wordpress/media-upload.zip').exists())

    def test_unassigned_page_export_displays_action_and_avoids_silent_omission(self):
        from pdf_to_web.review_state import ensure_review_document, save_review_document
        self.bootstrap()
        document = ensure_review_document(self.project)
        first = document['output_pages']['pages'][0]
        first['block_ids'].remove('p2')
        save_review_document(self.project, document)
        screen = self.client.get('/output-pages').text
        self.assertIn('Optional: arrange', screen)
        self.assertIn('Include unassigned content in this page', screen)
        self.assertIn('data-page-export="package" disabled', screen)
        self.assertIn('<details id="content-outline">', screen)
        bad_export = self.client.post('/api/output-pages/export', headers=self.headers(), json={})
        self.assertEqual(bad_export.status_code, 400)
        self.assertIn('Unassigned content: p2', bad_export.text)
        result = self.client.post('/api/output-pages/assign_unassigned', headers=self.headers(), json={'page_id': first['id']})
        self.assertEqual(result.status_code, 200, result.text)
        approve_publication_fixture(self.project)
        exported = self.client.post('/api/output-pages/export', headers=self.headers(), json={})
        self.assertEqual(exported.status_code, 200, exported.text)

    def test_accessibility_decisions_and_report_downloads(self):
        document = json.loads(original_path(self.project).read_text())
        document["blocks"].append({"id": "image", "type": "image", "src": "images/missing.png", "alt": "", "decorative": False, "provenance": {"source_page": 1}})
        document["review"]["issues"] = [{"code": "manual_check", "page": 1, "message": "Confirm source reading order."}]
        original_path(self.project).write_text(json.dumps(document))
        self.bootstrap()
        page = self.client.get("/accessibility")
        self.assertIn("Image needs an accessibility decision", page.text)
        self.assertIn("Required corrections cannot be waived", page.text)
        saved = self.client.post("/api/accessibility/diagnostic:manual_check:1", headers=self.headers(), json={"status": "approved", "note": "Reviewed with content owner."})
        self.assertEqual(saved.status_code, 200, saved.text)
        reopened = self.client.get("/api/document").json()["document"]
        self.assertEqual(reopened["accessibility_review"]["decisions"]["diagnostic:manual_check:1"]["status"], "approved")
        generated = self.client.post("/api/accessibility-report", headers=self.headers(), json={})
        self.assertEqual(generated.status_code, 200, generated.text)
        self.assertEqual(len(generated.json()["downloads"]), 2)
        for download in generated.json()["downloads"]:
            self.assertEqual(self.client.get(download["url"]).status_code, 200)

    def test_nested_list_uses_hierarchy_preview_instead_of_text_editor(self):
        document = json.loads(original_path(self.project).read_text())
        document["blocks"].append({
            "id": "steps", "type": "list", "ordered": True, "start": 3,
            "children": [{"id": "three", "type": "list_item", "content": "Step three", "children": [
                {"id": "details", "type": "list", "ordered": True, "marker_style": "lower-alpha", "children": [
                    {"id": "a", "type": "list_item", "content": "Detail A", "children": []}
                ]}
            ]}], "provenance": {"source_page": 1},
        })
        original_path(self.project).write_text(json.dumps(document))
        self.bootstrap()
        response = self.client.get("/structure")
        self.assertIn('class="list-structure-preview"', response.text)
        self.assertIn('<ol start="3"><li>Step three<ol type="a"><li>Detail A</li></ol></li></ol>', response.text)
        self.assertIn("Whole-list text editing is disabled", response.text)
        card = response.text[response.text.index('id="block-steps"'):]
        self.assertNotIn('textarea name="content"', card.split("</article>", 1)[0])

    @mock.patch("pdf_to_web.web.source_page_size", return_value=(612.0, 792.0))
    def test_structure_exposes_source_region_and_page_dimensions(self, page_size):
        self.bootstrap()
        document = json.loads(original_path(self.project).read_text())
        document["blocks"][0]["provenance"]["bounding_box"] = [36, 700, 300, 730]
        original_path(self.project).write_text(json.dumps(document))
        response = self.client.get("/structure")
        self.assertIn('data-bbox="[36, 700, 300, 730]"', response.text)
        self.assertIn('id="source-highlights"', response.text)
        self.assertIn('data-bboxes="[[36, 700, 300, 730]]"', response.text)
        self.assertIn('id="source-page-previous"', response.text)
        self.assertIn('id="source-page-number" type="number" min="1" max="2" value="1"', response.text)
        self.assertIn('id="source-page-next"', response.text)
        self.assertIn('data-page-count="2"', response.text)
        self.assertRegex(response.text, r'data-source-key="[0-9a-f]{16}"')
        self.assertRegex(response.text, r'data-source-url="/source-page/1\.png\?v=[0-9a-f]{16}"')
        self.assertIn('aria-label="Move block 1 to start" disabled', response.text)
        self.assertNotIn('data-action="up"', response.text)
        self.assertNotIn('data-action="down"', response.text)
        self.assertIn('aria-label="Move block 1 to start" disabled', response.text)
        self.assertIn('aria-label="Move block 3 to end" disabled', response.text)
        self.assertIn('id="previous-block"', response.text)
        self.assertIn('id="selected-block-page">No block selected</span>', response.text)
        self.assertIn('id="selected-block-position"', response.text)
        self.assertIn('id="next-block"', response.text)
        self.assertNotIn('<span class="block-meta"><span>Page 1</span>', response.text)
        self.assertIn('<span class="block-status status-unreviewed">Unreviewed</span>', response.text)
        self.assertIn('<label class="heading-level" hidden>Heading level<select name="level" disabled>', response.text)
        app_styles = self.client.get("/static/app.css")
        self.assertIn(".reading-order-header { position: sticky; top: var(--app-header-height);", app_styles.text)
        self.assertIn(".source-pane { position: sticky; top: calc(var(--app-header-height) + 1rem);", app_styles.text)
        self.assertIn(".blocks-pane button { width: auto;", app_styles.text)
        self.assertIn("button:disabled { opacity: 1; color: #4b5563; background: #e5e7eb; border-color: #6b7280; }", app_styles.text)
        self.assertIn(".block-status.status-approved, .block-status.status-reviewed { color: #166534; background: #dcfce7; }", app_styles.text)
        app_script = self.client.get("/static/app.js")
        self.assertIn("function navigateSourcePage(page)", app_script.text)
        self.assertIn("regions.forEach((bbox) =>", app_script.text)
        self.assertIn("function updateStickyHeaderOffset()", app_script.text)
        self.assertIn("--structure-scroll-offset", app_script.text)
        self.assertIn("card.scrollIntoView({ block: 'start', behavior: 'instant' })", app_script.text)
        self.assertIn("`Page ${cards[index].dataset.page}`", app_script.text)
        self.assertIn("await loadSourcePageImage(sourceUrl)", app_script.text)
        self.assertIn("firstCard = blockCards().find", app_script.text)
        self.assertIn("else delete values.level", app_script.text)
        self.assertIn("querySelector('select').disabled", app_script.text)
        self.assertIn("async function copyExportHtml(file)", app_script.text)
        self.assertIn("file.kind === 'template_body' ? 'Copy content for template' : 'Copy HTML'", app_script.text)
        self.assertIn("navigator.clipboard.writeText(content)", app_script.text)
        metadata = self.client.get("/api/source-page/1")
        self.assertEqual(metadata.json(), {"page": 1, "width": 612.0, "height": 792.0})
        page_size.assert_called_once_with(self.project.resolve(), 1)

    @mock.patch('pdf_to_web.web.render_source_page')
    def test_source_image_failure_reports_detail_without_changing_review(self, render):
        from pdf_to_web.errors import PdfToWebError
        from pdf_to_web.review_state import ensure_review_document, review_path
        self.bootstrap()
        ensure_review_document(self.project)
        before = review_path(self.project).read_bytes()
        render.side_effect = PdfToWebError('Poppler pdftoppm was not found. Install Poppler, then restart.')
        response = self.client.get('/source-page/1.png?v=synthetic-source-key')
        self.assertEqual(response.status_code, 404)
        self.assertIn('Install Poppler', response.json()['detail'])
        self.assertEqual(review_path(self.project).read_bytes(), before)
        page = self.client.get('/structure').text
        self.assertIn('id="source-page-render-status" role="status" aria-live="polite"', page)
        self.assertIn('id="source-page-retry"', page)
        self.assertIn('Open source PDF page 1', page)

    def test_project_loading_requires_server_issued_selection(self):
        self.bootstrap()
        bad = self.client.post("/api/projects/open", headers=self.headers(), json={"path": str(self.project)})
        self.assertEqual(bad.status_code, 400)
        with mock.patch("pdf_to_web.web.choose_project_folder", return_value=self.project):
            picked = self.client.post("/api/picker/project", headers=self.headers(), json={})
        self.assertNotIn(str(self.project.parent), json.dumps(picked.json()))
        opened = self.client.post("/api/projects/open", headers=self.headers(), json={"selection_token": picked.json()["selection"]["token"]})
        self.assertEqual(opened.status_code, 200)

    def test_recent_projects_persist_across_app_restart_and_can_be_removed(self):
        self.bootstrap()
        first_page = self.client.get("/")
        self.assertIn("Web fixture", first_page.text)
        self.assertIn(f"/{self.project.parent.name}/{self.project.name}", first_page.text)
        self.assertIn(str(self.project.resolve()), first_page.text)
        self.assertIn("Last opened", first_page.text)

        reopened_config = WebAppConfig(
            project=None,
            recent_store=self.config.recent_store,
            projects_root=self.config.projects_root,
            port=54322,
            bootstrap_token="restart-bootstrap",
            session_token="restart-session",
            csrf_token="restart-csrf",
        )
        restarted = TestClient(create_app(reopened_config), base_url="http://127.0.0.1:54322")
        restarted.get("/bootstrap/restart-bootstrap", follow_redirects=False)
        restarted_page = restarted.get("/")
        self.assertIn("Web fixture", restarted_page.text)
        token = next(iter(restarted.app.state.project_selections))
        removed = restarted.post(
            "/api/projects/remove-recent",
            headers={"origin": "http://127.0.0.1:54322", CSRF_HEADER: "restart-csrf"},
            json={"selection_token": token},
        )
        self.assertEqual(removed.status_code, 200)
        self.assertNotIn("Web fixture", restarted.get("/").text)

    def test_display_project_path_starts_at_repository_folder(self):
        repository = Path("/Users/example/Documents/Codex/pdf-to-web")
        project = repository / "sample_runs" / "run-one"
        with mock.patch("pdf_to_web.web.REPOSITORY_ROOT", repository):
            visible = _display_project_path(project, Path("/Users/example/Documents/PDF to Web Projects"))
        self.assertEqual(visible, "/pdf-to-web/sample_runs/run-one")

    @mock.patch("pdf_to_web.web.normalize_project")
    @mock.patch("pdf_to_web.web.run_extraction")
    @mock.patch("pdf_to_web.web.import_pdf")
    @mock.patch("pdf_to_web.web.choose_pdf_file", return_value=Path("/tmp/source.pdf"))
    def test_project_creation_runs_browser_workflow(self, choose, intake, extract, normalize):
        self.bootstrap()
        choose.return_value = self.project / 'source/original.pdf'
        normalize.side_effect = lambda root: original_path(root).write_bytes(original_path(self.project).read_bytes())
        result = self.client.post(
            "/api/projects/create", headers=self.headers(), json={"title": "New Report"}
        )
        self.assertEqual(result.status_code, 200, result.text)
        created = (self.config.projects_root / "new-report").resolve()
        self.assertTrue((created / "project.json").is_file())
        intake.assert_called_once_with(created, choose.return_value)
        extract.assert_called_once_with(created, False)
        normalize.assert_called_once_with(created)
        self.assertEqual(self.client.app.state.get_active_project(), created)
        stored = json.loads(self.config.recent_store.read_text())
        self.assertEqual(stored["projects"][0]["path"], str(created))

    def test_edit_persistence_type_level_exclusion_and_reorder(self):
        self.bootstrap()
        edited = self.client.post("/api/blocks/p1", headers=self.headers(), json={"type": "heading", "level": 3, "content": "Reviewed", "review_status": "approved"})
        self.assertEqual(edited.status_code, 200, edited.text)
        excluded = self.client.post("/api/blocks/p2/exclude", headers=self.headers(), json={})
        self.assertEqual(excluded.status_code, 200)
        moved = self.client.post("/api/blocks/p1/up", headers=self.headers(), json={})
        self.assertEqual(moved.status_code, 200)
        reopened = self.client.get("/api/document").json()["document"]
        self.assertEqual(reopened["blocks"][0]["id"], "p1")
        self.assertEqual(reopened["blocks"][0]["level"], 3)
        self.assertEqual(reopened["blocks"][2]["review"]["status"], "excluded")

    def test_merge_split_and_review_states(self):
        self.bootstrap()
        self.assertEqual(self.client.post("/api/blocks/p1/merge", headers=self.headers(), json={}).status_code, 200)
        content = self.client.get("/api/document").json()["document"]["blocks"][1]["content"]
        self.assertIn("Original two", content)
        split = self.client.post("/api/blocks/p1/split", headers=self.headers(), json={"offset": len("Original one")})
        self.assertEqual(split.status_code, 200, split.text)
        flagged = self.client.post("/api/blocks/p1/flag", headers=self.headers(), json={})
        self.assertEqual(flagged.status_code, 200)

    def test_preview_and_exports_use_reviewed_state(self):
        self.bootstrap()
        self.client.post("/api/blocks/p1", headers=self.headers(), json={"content": "Reviewed export text", "review_status": "approved"})
        approve_publication_fixture(self.project)
        preview = self.client.get("/api/preview/html")
        self.assertIn("Reviewed export text", preview.text)
        for target in ("html", "gutenberg", "wordpress-xml"):
            with self.subTest(target=target):
                result = self.client.post("/api/export", headers=self.headers(), json={"target": target, "profile": "generic", "post_type": "page"})
                self.assertEqual(result.status_code, 200, result.text)
                extension = {"html": ".html", "gutenberg": ".html", "wordpress-xml": ".xml"}[target]
                self.assertTrue(result.json()["files"][0].endswith(f"fixture{extension}"))
                self.assertEqual(result.json()["project_root"], str(self.project.resolve()))
                download = result.json()["downloads"][0]
                self.assertEqual(download["path"], result.json()["files"][0])
                downloaded = self.client.get(download["url"])
                self.assertEqual(downloaded.status_code, 200)
                self.assertIn("attachment", downloaded.headers["content-disposition"])
                output = self.project / result.json()["files"][0]
                self.assertIn("Reviewed export text", output.read_text())

        self.assertEqual(self.client.get("/download/project.json").status_code, 404)
        self.assertEqual(self.client.get("/download/output/missing.html").status_code, 404)

    def test_wordpress_preview_consumes_actual_gutenberg_output(self):
        self.bootstrap()
        self.client.post("/api/blocks/p1", headers=self.headers(), json={"content": "Reviewed Gutenberg preview text"})
        with mock.patch(
            "pdf_to_web.web.render_gutenberg_preview",
            return_value=WordPressPreview(
                '<p>Reviewed Gutenberg preview text</p>',
                ("core/paragraph",),
                ("wsuwp/example",),
            ),
        ) as render:
            response = self.client.get("/api/preview/wordpress?profile=wsuwp")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Reviewed Gutenberg preview text", render.call_args.args[0])
        self.assertNotIn("<!-- wp:wsuwp/section", render.call_args.args[0])
        self.assertIn("Unsupported preview blocks", response.text)
        self.assertIn("default-src 'none'", response.headers["content-security-policy"])

    def test_local_image_preview_and_export_media_summary(self):
        self.bootstrap()
        image_dir = self.project / "extraction" / "raw" / "images"
        image_dir.mkdir(parents=True, exist_ok=True)
        (image_dir / "screen.png").write_bytes(b"image-data")
        document = json.loads(original_path(self.project).read_text())
        document["blocks"].append({"id": "image", "type": "image", "src": "images/screen.png", "alt": "Login screen", "caption": "Sign in", "decorative": False, "provenance": {"source_page": 1}})
        original_path(self.project).write_text(json.dumps(document))
        structure = self.client.get("/structure")
        self.assertIn('class="block-form image-block-form"', structure.text)
        self.assertIn('name="alt"', structure.text)
        self.assertIn('name="caption"', structure.text)
        self.assertIn('name="decorative"', structure.text)
        edited_image = self.client.post("/api/blocks/image", headers=self.headers(), json={"alt": "Updated login screen", "caption": "Updated sign in", "decorative": False, "review_status": "approved"})
        self.assertEqual(edited_image.status_code, 200, edited_image.text)
        semantic = self.client.get("/api/preview/html")
        self.assertIn('alt="Updated login screen"', semantic.text)
        self.assertIn('src="/api/preview/images/screen.png"', semantic.text)
        self.assertEqual(self.client.get("/api/preview/images/screen.png").status_code, 200)
        with mock.patch("pdf_to_web.web.render_gutenberg_preview", return_value=WordPressPreview("<p>preview</p>", ("core/image",), ()) ) as render:
            self.client.get("/api/preview/wordpress")
        self.assertIn('src="/api/preview/images/screen.png"', render.call_args.args[0])
        approve_publication_fixture(self.project)
        result = self.client.post("/api/export", headers=self.headers(), json={"target": "gutenberg", "profile": "generic", "post_type": "page"})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["media"]["unresolved"], 1)
        self.assertTrue(any(item["path"].endswith("media-manifest.md") for item in result.json()["downloads"]))
        self.assertTrue(any(item["path"].endswith("media-mapping.csv") for item in result.json()["downloads"]))
        self.assertTrue(any(item["path"].endswith("media-upload.zip") for item in result.json()["downloads"]))
        mapping = "block_id,asset_filename,wordpress_attachment_id,wordpress_url,alt_text,caption\nimage,screen.png,91,https://example.edu/uploads/screen.png,Updated alt,Updated caption\n"
        imported = self.client.post("/api/media-mapping", headers=self.headers(), json={"csv": mapping})
        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual(imported.json()["mapped"], 1)
        approve_publication_fixture(self.project)
        regenerated = self.client.post("/api/export", headers=self.headers(), json={"target": "gutenberg", "profile": "generic", "post_type": "page"})
        markup = (self.project / regenerated.json()["files"][0]).read_text()
        self.assertIn('src="https://example.edu/uploads/screen.png"', markup)
        self.assertIn('class="wp-image-91"', markup)

        media_xml = '''<rss xmlns:wp="http://wordpress.org/export/1.2/"><channel><item>
<wp:post_id>92</wp:post_id><wp:post_type>attachment</wp:post_type>
<wp:attachment_url>https://example.edu/uploads/screen.png</wp:attachment_url>
</item></channel></rss>'''
        wxr_imported = self.client.post("/api/media-mapping-wxr", headers=self.headers(), json={"xml": media_xml})
        self.assertEqual(wxr_imported.status_code, 200, wxr_imported.text)

    def test_preview_page_has_distinct_sandboxed_modes(self):
        self.bootstrap()
        response = self.client.get("/preview")
        self.assertIn("Semantic HTML", response.text)
        self.assertIn("WordPress Preview", response.text)
        self.assertIn('sandbox="allow-same-origin"', response.text)

    def test_wordpress_is_initial_preview_for_document_and_pages_without_review_changes(self):
        from html.parser import HTMLParser
        from urllib.parse import parse_qs, urlparse
        from pdf_to_web.project import save_project
        from pdf_to_web.review_state import ensure_review_document, review_path

        class Frames(HTMLParser):
            def __init__(self, markup):
                super().__init__()
                self.frames = []
                self.feed(markup)

            def handle_starttag(self, tag, attrs):
                if tag == 'iframe':
                    self.frames.append(dict(attrs))

        self.bootstrap()
        ensure_review_document(self.project)
        before = review_path(self.project).read_bytes()
        for profile in ('generic', 'wsuwp'):
            project = load_project(self.project)
            project['export']['wordpress_profile'] = profile
            save_project(self.project, project)
            for route in ('/preview', '/output-pages'):
                with self.subTest(profile=profile, route=route):
                    page = self.client.get(route)
                    frame = Frames(page.text).frames[0]
                    query = parse_qs(urlparse(frame['src']).query)
                    self.assertEqual(query['profile'], [profile])
                    self.assertIn('WordPress', frame['title'])
                    self.assertEqual(frame['sandbox'], 'allow-same-origin')
                    self.assertIn('<option value="' + profile + '" selected>', page.text)
                    if route == '/output-pages':
                        self.assertEqual(query['mode'], ['wordpress'])
                    else:
                        self.assertEqual(urlparse(frame['src']).path, '/api/preview/wordpress')
                    with mock.patch('pdf_to_web.web.render_gutenberg_preview',
                                    return_value=WordPressPreview('<p>Converted saved content</p>', ('core/paragraph',), ())) as render:
                        rendered = self.client.get(frame['src'])
                    self.assertEqual(rendered.status_code, 200)
                    self.assertIn('Converted saved content', rendered.text)
                    self.assertIn('Original one', render.call_args.args[0])
                    self.assertEqual(review_path(self.project).read_bytes(), before)

    def test_blocked_document_cannot_export_gutenberg_or_wxr(self):
        data = json.loads(original_path(self.project).read_text())
        data["review"]["status"] = "conversion_blocked"
        original_path(self.project).write_text(json.dumps(data))
        self.bootstrap()
        result = self.client.post("/api/export", headers=self.headers(), json={"target": "wordpress-xml", "profile": "generic", "post_type": "page"})
        self.assertEqual(result.status_code, 400)
        self.assertIn("blocked", result.json()["error"].lower())
        html_result = self.client.post("/api/export", headers=self.headers(), json={"target": "html", "profile": "generic", "post_type": "page"})
        self.assertEqual(html_result.status_code, 400)
        preview_result = self.client.get("/api/preview/wordpress")
        self.assertEqual(preview_result.status_code, 200)
        self.assertIn("Gutenberg export is blocked", preview_result.text)
        edit_result = self.client.post("/api/blocks/p1/approve", headers=self.headers(), json={})
        self.assertEqual(edit_result.status_code, 409)

    def test_state_changes_require_origin_and_csrf(self):
        self.bootstrap()
        missing = self.client.post("/api/blocks/p1/approve", headers={CSRF_HEADER: "csrf"}, json={})
        wrong = self.client.post("/api/blocks/p1/approve", headers={"origin": "http://127.0.0.1:54321", CSRF_HEADER: "wrong"}, json={})
        self.assertEqual((missing.status_code, wrong.status_code), (403, 403))

    def test_safe_path_and_loopback_helpers(self):
        self.assertTrue(is_allowed_host("127.0.0.1:54321", 54321))
        self.assertFalse(is_allowed_host("example.com:54321", 54321))
        self.assertTrue(is_allowed_origin("http://localhost:54321", 54321))
        self.assertTrue(static_path("pico.min.css").is_file())
        with self.assertRaises(ValueError):
            safe_project_file(self.project, "../outside.pdf")

    @mock.patch("pdf_to_web.web.webbrowser.open")
    @mock.patch("pdf_to_web.web.socket.create_connection")
    def test_browser_opens_only_after_server_is_ready(self, connect, browser_open):
        connection = mock.MagicMock()
        connect.side_effect = [ConnectionRefusedError, connection]

        with mock.patch("pdf_to_web.web.time.sleep"):
            open_browser_when_ready(
                "http://127.0.0.1:54321/bootstrap/token",
                "127.0.0.1",
                54321,
            )

        self.assertEqual(connect.call_count, 2)
        browser_open.assert_called_once_with("http://127.0.0.1:54321/bootstrap/token")


if __name__ == "__main__":
    unittest.main()
