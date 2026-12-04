"""Table display must preserve data, headers, spans and publication boundaries."""
import copy
import json
import unittest
from unittest import mock

from pdf_to_web.exporters import html, gutenberg, wxr
from pdf_to_web.review_state import original_path, review_path, ensure_review_document
from pdf_to_web.table_display import preview_tables
from pdf_to_web.wordpress_preview import WordPressPreview
import test_web_app as web_tests


def table_fixture():
    return {'id': 'rubric', 'type': 'table', 'caption': 'Practice & assessment',
            'provenance': {'source_page': 1},
            'table_accessibility': {'header_row': True, 'header_column': True},
            'rows': [['Category', 'Novice', 'Beginner', 'Competent', 'Proficient', 'Expert'],
                     ['Assessment', 'Guidance', 'Distinguishes', 'Recognizes', 'Classifies', 'Anticipates'],
                     ['Teaching', {'content': 'Shared description', 'column_span': 2}, 'Rephrases', 'Modifies', 'Identifies']]}


class TableDisplayTests(unittest.TestCase):
    def test_standalone_html_preserves_semantics_and_is_self_contained(self):
        table = table_fixture()
        before = copy.deepcopy(table)
        markup = html.render_document({'blocks': [table]})
        self.assertIn('class="pdf-table-scroll" role="region" tabindex="0"', markup)
        self.assertIn('aria-label="Practice &amp; assessment"', markup)
        self.assertIn('<caption>Practice &amp; assessment</caption>', markup)
        self.assertIn('<th scope="col">Expert</th>', markup)
        self.assertIn('<th scope="row">Assessment</th>', markup)
        self.assertIn('colspan="2">Shared description', markup)
        self.assertIn('<style>', markup)
        self.assertIn('<script>', markup)
        self.assertNotIn('src="/static/', markup)
        self.assertEqual(table, before)

    def test_script_free_preview_keeps_css_and_keyboard_fallback(self):
        markup = html.render_document({'blocks': [table_fixture()]}, interactive_tables=False)
        self.assertIn('<style>', markup)
        self.assertNotIn('<script>', markup)
        self.assertIn('tabindex="0"', markup)
        self.assertNotIn('table-scroll', html.render_document({'blocks': []}))

    def test_wordpress_decoration_is_display_only(self):
        document = {'blocks': [table_fixture()]}
        before = copy.deepcopy(document)
        native = gutenberg.render_document(document)
        decorated = preview_tables(native)
        self.assertEqual(decorated.count('<table>'), 1)
        self.assertIn('<figure class="wp-block-table"><div class="pdf-table-container">', decorated)
        self.assertIn('<!-- wp:table -->', native)
        self.assertNotIn('pdf-table-scroll', native)
        self.assertNotIn('pdf-table-scroll', wxr.render_wxr([{'slug': 'rubric', 'content': native}]))
        self.assertEqual(document, before)

    def test_excluded_table_remains_inspectable_but_is_omitted_from_publication(self):
        table = table_fixture()
        table['review'] = {'status': 'excluded'}
        self.assertIn('<th scope="row">Assessment</th>', html.render_table(table))
        self.assertNotIn('<table>', html.render_document({'blocks': [table]}))


class TableDisplayRoutes(unittest.TestCase):
    def setUp(self):
        self.fixture = web_tests.WebAppTests('test_output_pages_routes_use_session_csrf_and_persistent_undo')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.bootstrap()
        path = original_path(self.fixture.project)
        document = json.loads(path.read_text(encoding='utf-8'))
        document['blocks'].append(table_fixture())
        path.write_text(json.dumps(document), encoding='utf-8')

    def test_structure_uses_reviewed_table_headers_and_spans(self):
        response = self.fixture.client.get('/structure')
        self.assertEqual(response.status_code, 200)
        self.assertIn('<th scope="row">Assessment</th>', response.text)
        self.assertIn('colspan="2">Shared description', response.text)
        self.assertIn('/static/table-scroll.js', response.text)
        self.assertIn('/static/table-scroll.css', response.text)

    def test_document_and_arranged_previews_preserve_state_and_script_free_sandbox(self):
        from pdf_to_web.output_pages import pages
        document = ensure_review_document(self.fixture.project)
        slug = pages(document)[0]['slug']
        saved = review_path(self.fixture.project).read_bytes()
        native = gutenberg.render_document({'blocks': [table_fixture()]})
        with mock.patch('pdf_to_web.web.render_gutenberg_preview', return_value=WordPressPreview(native, ('core/table',), ())):
            for route in ['/api/preview/html', '/api/preview/wordpress',
                          f'/output-preview/{slug}.html', f'/output-preview/{slug}.html?mode=wordpress']:
                response = self.fixture.client.get(route)
                self.assertEqual(response.status_code, 200, route)
                self.assertIn('class="pdf-table-scroll"', response.text, route)
                self.assertNotIn('<script>', response.text, route)
                self.assertIn('default-src \'none\'', response.headers['content-security-policy'])
        self.assertEqual(review_path(self.fixture.project).read_bytes(), saved)
        self.assertIn('sandbox="allow-same-origin"', self.fixture.client.get('/preview').text)
