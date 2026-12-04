"""Presentation assets for tables; no changes to reviewed content or native blocks."""
from functools import lru_cache
from pathlib import Path
import html
import re


@lru_cache
def table_asset(name: str) -> str:
    return (Path(__file__).parent / 'static' / name).read_text(encoding='utf-8')


def scrollable_table(markup: str, label: str = 'Data table') -> str:
    # A named keyboard stop remains usable even without JavaScript. Enhancement
    # removes the stop when the table fits and supplies an overflow-only hint.
    return ('<div class="pdf-table-container"><div class="pdf-table-scroll" '
            'role="region" tabindex="0" aria-label="' + html.escape(label, quote=True)
            + '">' + markup + '</div></div>')


def preview_tables(markup: str) -> str:
    """Decorate flat tables emitted by our native-block converter, for display only."""
    return re.sub(r'<table\b[^>]*>.*?</table>',
                  lambda match: scrollable_table(match.group()), markup, flags=re.DOTALL)


def table_head(*, interactive: bool = False) -> str:
    styles = '<style>' + table_asset('table-scroll.css') + '</style>'
    if interactive:
        styles += '<script>' + table_asset('table-scroll.js') + '</script>'
    return styles
