import fitz  # PyMuPDF
from docx import Document
from docx.shared import Inches
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from cleanup import (
    normalize_unicode,
    fix_common_pdf_encoding,
    repair_bullet_linebreaks,
    clean_page_text,
)
from structure_detector import (
    classify_line,
    clean_bullet_text,
    strip_numbered_prefix,
)


def _add_page_break(doc: Document) -> None:
    para = doc.add_paragraph()
    run = para.add_run()
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    run._r.append(br)

def _get_abstract_num_id(doc: Document, num_id: int):
    numbering_part = doc.part.numbering_part
    if not numbering_part:
        return None
    numbering = numbering_part._element
    for num in numbering.findall(qn('w:num')):
        if num.get(qn('w:numId')) == str(num_id):
            ab = num.find(qn('w:abstractNumId'))
            return ab.get(qn('w:val')) if ab is not None else None
    return None

def _create_restarted_numId(doc: Document, style_numId: int) -> int:
    numbering_part = doc.part.numbering_part
    if not numbering_part:
        return style_numId
    numbering = numbering_part._element
    abstract_num_id = _get_abstract_num_id(doc, style_numId)
    if abstract_num_id is None:
        return style_numId
    
    existing_ids = [int(n.get(qn('w:numId'))) for n in numbering.findall(qn('w:num'))]
    next_numId = max(existing_ids) + 1 if existing_ids else 1
    
    new_num = OxmlElement('w:num')
    new_num.set(qn('w:numId'), str(next_numId))
    
    abNumId_elem = OxmlElement('w:abstractNumId')
    abNumId_elem.set(qn('w:val'), str(abstract_num_id))
    new_num.append(abNumId_elem)
    
    lvlOverride = OxmlElement('w:lvlOverride')
    lvlOverride.set(qn('w:ilvl'), "0")
    startOverride = OxmlElement('w:startOverride')
    startOverride.set(qn('w:val'), "1")
    lvlOverride.append(startOverride)
    new_num.append(lvlOverride)
    
    numbering.append(new_num)
    return next_numId

def _set_paragraph_numId(paragraph, numId_val: int) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    numPr = pPr.get_or_add_numPr()
    numId_elem = numPr.find(qn('w:numId'))
    if numId_elem is None:
        numId_elem = OxmlElement('w:numId')
        numPr.append(numId_elem)
    numId_elem.set(qn('w:val'), str(numId_val))


def convert_pdf_to_docx(
    pdf_path: str,
    docx_path: str,
    preserve_page_breaks: bool = False,
) -> dict:
    pdf = fitz.open(pdf_path)
    page_count = len(pdf)

    if page_count == 0:
        raise ValueError("PDF has no pages.")

    # ── Sample font sizes across the whole document to establish body size ───
    all_sizes: list[float] = []
    for page in pdf:
        try:
            for blk in page.get_text("dict")["blocks"]:
                if blk.get("type") == 0:
                    for ln in blk.get("lines", []):
                        for sp in ln.get("spans", []):
                            if sp.get("text", "").strip():
                                all_sizes.append(sp["size"])
        except Exception:
            pass

    all_sizes.sort()
    body_size: float = all_sizes[len(all_sizes) // 2] if all_sizes else 11.0
    heading_threshold = body_size * 1.15

    # ── Build the Word document ──────────────────────────────────────────────
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.25)
        section.right_margin = Inches(1.25)

    # Stats
    headings_found = 0
    bullets_converted = 0
    chars_fixed = 0
    low_text_pages = 0

    # Numbering state
    try:
        style_numId = int(doc.styles["List Number"]._element.pPr.numPr.numId.val)
    except Exception:
        style_numId = 1
    
    current_list_numId = style_numId
    reset_list_numbering_next = False

    for page_idx, page in enumerate(pdf):
        raw_text = page.get_text().strip()

        if len(raw_text) < 20:
            low_text_pages += 1
            if preserve_page_breaks and page_idx < page_count - 1:
                _add_page_break(doc)
            continue

        # ── Try dict-mode extraction (preserves font metadata) ───────────────
        try:
            blocks = page.get_text("dict")["blocks"]
        except Exception:
            # Fallback: plain-text extraction when dict mode fails
            cleaned, count = clean_page_text(raw_text)
            chars_fixed += count
            for line in cleaned.split("\n"):
                line = line.strip()
                if line:
                    doc.add_paragraph(line)
            if preserve_page_breaks and page_idx < page_count - 1:
                _add_page_break(doc)
            continue

        for blk in blocks:
            if blk.get("type") != 0:
                continue  # skip image / non-text blocks

            # ── Extract per-line data from spans ─────────────────────────────
            lines_data: list[dict] = []
            for ln in blk.get("lines", []):
                raw_txt = ""
                max_sz = 0.0
                bold = False

                for sp in ln.get("spans", []):
                    span_text, count = normalize_unicode(sp.get("text", ""))
                    raw_txt += span_text
                    chars_fixed += count
                    sz = sp.get("size", body_size)
                    if sz > max_sz:
                        max_sz = sz
                    if sp.get("flags", 0) & 16:  # bit 4 = bold
                        bold = True

                # Apply per-line text fixes before classification
                raw_txt = repair_bullet_linebreaks(raw_txt)
                raw_txt = fix_common_pdf_encoding(raw_txt)

                # A single PDF line may now contain multiple logical lines
                # after repair_bullet_linebreaks splits mid-sentence bullets.
                for sub_line in raw_txt.split("\n"):
                    sub_line = sub_line.strip()
                    if sub_line:
                        lines_data.append({
                            "text": sub_line,
                            "size": max_sz or body_size,
                            "bold": bold,
                        })

            if not lines_data:
                continue

            # ── Classify each line and build document elements ────────────────
            # Body lines are buffered and flushed as a single paragraph when a
            # non-body element (heading / bullet) is encountered, or at end of block.
            para_buffer: list[str] = []

            def flush() -> None:
                if para_buffer:
                    doc.add_paragraph(" ".join(para_buffer))
                    para_buffer.clear()

            for ld in lines_data:
                kind = classify_line(ld["text"], ld["size"], body_size, ld["bold"])

                if kind == "heading":
                    flush()
                    style = "Heading 1" if ld["size"] >= heading_threshold * 1.2 else "Heading 2"
                    doc.add_paragraph(ld["text"], style=style)
                    headings_found += 1
                    reset_list_numbering_next = True

                elif kind == "numbered_heading":
                    flush()
                    # Preserve the number prefix — "1. Division of Work" stays intact
                    doc.add_paragraph(ld["text"], style="Heading 2")
                    headings_found += 1
                    reset_list_numbering_next = True

                elif kind == "bullet":
                    flush()
                    p = doc.add_paragraph(style="List Bullet")
                    p.add_run(clean_bullet_text(ld["text"]))
                    bullets_converted += 1

                elif kind == "numbered_list":
                    flush()
                    p = doc.add_paragraph(style="List Number")
                    if reset_list_numbering_next:
                        current_list_numId = _create_restarted_numId(doc, style_numId)
                        reset_list_numbering_next = False
                    _set_paragraph_numId(p, current_list_numId)
                    p.add_run(strip_numbered_prefix(ld["text"]))
                    bullets_converted += 1

                else:  # body
                    para_buffer.append(ld["text"])

            flush()  # flush any remaining body lines at end of block

        if preserve_page_breaks and page_idx < page_count - 1:
            _add_page_break(doc)

    doc.save(docx_path)
    pdf.close()

    return {
        "page_count": page_count,
        "pages_with_text": page_count - low_text_pages,
        "scanned_warning": low_text_pages > page_count * 0.5,
        "headings_found": headings_found,
        "bullets_converted": bullets_converted,
        "chars_fixed": chars_fixed,
    }
