from __future__ import annotations

import copy
import html
from typing import Any
from ..table_display import scrollable_table, table_head

from .common import blocks_with_image_descriptions, block_anchors, image_src, is_excluded, is_footnote_body, render_footnotes_list, render_inline, table_cell, publication_document, list_render_items


def _list(block: dict[str, Any]) -> str:
    tag = "ol" if block.get("ordered") else "ul"
    style_types = {"lower-alpha": "a", "upper-alpha": "A", "lower-roman": "i", "upper-roman": "I"}
    type_attr = f' type="{style_types[block["marker_style"]]}"' if block.get("ordered") and block.get("marker_style") in style_types else ""
    start_attr = f' start="{int(block["start"])}"' if block.get("ordered") and int(block.get("start", 1)) != 1 else ""
    items: list[str] = []
    for child in list_render_items(block):
        if is_excluded(child) or is_footnote_body(child):
            continue
        if child.get("type") == "list_item":
            nested = "".join(
                _block(grandchild) for grandchild in child.get("children", [])
            )
            items.append(f"<li>{render_inline(child)}{nested}</li>")
        else:
            items.append(f"<li>{_block(child)}</li>")
    return f"<{tag}{type_attr}{start_attr}>{''.join(items)}</{tag}>"


def render_table(block: dict[str, Any]) -> str:
    """Render retained table semantics, including in the excluded-content editor."""
    caption = block.get("caption")
    table_review = block.get("table_accessibility", {})
    header_row = table_review.get("header_row", True)
    header_column = table_review.get("header_column", False)
    parts = ["<table>"]
    if caption:
        parts.append(f"<caption>{html.escape(str(caption))}</caption>")
    for row_index, row in enumerate(block.get("rows", [])):
        parts.append("<tr>")
        for column_index, cell in enumerate(row):
            cell_tag = "th" if (header_row and row_index == 0) or (header_column and column_index == 0) else "td"
            content, row_span, column_span = table_cell(cell)
            scope = ""
            if cell_tag == "th":
                scope = ' scope="col"' if header_row and row_index == 0 else ' scope="row"'
            spans = ""
            if row_span > 1:
                spans += f' rowspan="{row_span}"'
            if column_span > 1:
                spans += f' colspan="{column_span}"'
            parts.append(f"<{cell_tag}{scope}{spans}>{html.escape(content)}</{cell_tag}>")
        parts.append("</tr>")
    parts.append("</table>")
    return scrollable_table("".join(parts), str(caption or 'Data table'))


def _block(block: dict[str, Any]) -> str:
    if is_excluded(block) or is_footnote_body(block) or block.get('publication_title_only'):
        return ""
    block_type = block.get("type")
    if block.get("export_as_part_of_image"):
        return ""
    if block_type == "heading":
        level = max(1, min(6, int(block.get("level", 2))))
        return f"<h{level}>{render_inline(block)}</h{level}>"
    if block_type in {"paragraph", "caption", "callout"}:
        return f"<p>{render_inline(block)}</p>"
    if block_type == "quote":
        return f"<blockquote><p>{render_inline(block)}</p></blockquote>"
    if block_type == "list":
        return _list(block)
    if block_type == "image":
        alt = "" if block.get("decorative") else html.escape(str(block.get("alt", "")), quote=True)
        image = f'<img src="{image_src(block)}" alt="{alt}">'
        caption = block.get("caption")
        if caption:
            return f"<figure>{image}<figcaption>{html.escape(str(caption))}</figcaption></figure>"
        return f"<figure>{image}</figure>"
    if block_type == "table":
        return render_table(block)
    if block_type == "page_break":
        return "<hr>"
    role = block.get("role")
    role_attr = f' data-role="{html.escape(str(role), quote=True)}"' if role else ""
    return f'<div data-pdf-to-web-type="unknown"{role_attr}>{render_inline(block)}</div>'


def render_block(block: dict[str, Any], *, document: dict[str, Any] | None = None) -> str:
    """Render saved block semantics with its notes, without document title projection.

    This display projection never changes the reviewed model. Only backlinks
    belonging to references visible in this fragment are included.
    """
    markup = _block(block)
    if not markup or document is None:
        return markup

    def references(node):
        if is_excluded(node) or is_footnote_body(node) or node.get('export_as_part_of_image'):
            return []
        return [ref for ref in node.get('footnote_references', []) if isinstance(ref, dict)] + [
            ref for child in node.get('children', []) for ref in references(child)]

    refs = references(block)
    reference_ids = {ref.get('id') for ref in refs}
    note_ids = {ref.get('footnote_id') for ref in refs}
    notes = []
    for note in document.get('footnotes', []):
        if not isinstance(note, dict) or note.get('id') not in note_ids:
            continue
        note = copy.deepcopy(note)
        note['references'] = [ref for ref in note.get('references', [])
                              if isinstance(ref, dict) and ref.get('id') in reference_ids]
        notes.append(note)
    return markup + render_footnotes_list({'footnotes': notes})


def render_document(document: dict[str, Any], *, annotate_blocks: bool = False, body_only: bool = False, template_title: bool = False, interactive_tables: bool = True) -> str:
    document = publication_document(document, template_title=body_only and template_title)
    title = html.escape(str(document.get("metadata", {}).get("title", "Untitled document")))
    anchors = set(document.get("output_anchor_ids", []))
    body_parts = []
    for block in blocks_with_image_descriptions(document):
        markup = _block(block)
        if annotate_blocks and markup:
            markup = markup.replace('>', f' data-pdf-block-id="{html.escape(str(block.get("id", "")), quote=True)}">', 1)
        body_parts.append(block_anchors(block, anchors) + markup)
    footnotes = render_footnotes_list(document)
    if footnotes:
        body_parts.append(footnotes)
    body = "\n".join(body_parts)
    if body_only:
        return body + '\n'
    table_assets = table_head(interactive=interactive_tables) if 'class="pdf-table-scroll"' in body else ''
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n{table_assets}</head>\n<body>\n<main>\n{body}\n</main>\n"
        "</body>\n</html>\n"
    )
