from io import BytesIO

import pymupdf
from docx import Document

from docmind.parsing import parse_document


def test_txt_headings_and_locators():
    parsed = parse_document(b"# Policy\nAnnual leave is 20 days.\n\n# Scope\nAll staff.\n", "txt")
    assert [block.section for block in parsed.blocks] == ["Policy", "Scope"]
    assert all(block.page_number is None for block in parsed.blocks)
    assert parsed.blocks[0].locator.startswith("text lines")


def test_docx_uses_paragraph_locator_not_made_up_page():
    document = Document()
    document.add_heading("Leave policy", level=1)
    document.add_paragraph("Employees get 20 days of leave.")
    data = BytesIO()
    document.save(data)
    parsed = parse_document(data.getvalue(), "docx")
    assert parsed.blocks[0].section == "Leave policy"
    assert parsed.blocks[0].page_number is None
    assert "paragraph" in parsed.blocks[0].locator


def test_pdf_retains_real_page_number():
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Synthetic policy text for page one")
    document.new_page().insert_text((72, 72), "Synthetic policy text for page two")
    parsed = parse_document(document.tobytes(), "pdf", ocr_min_chars=1)
    assert {block.page_number for block in parsed.blocks} == {1, 2}


def test_scanned_pdf_uses_ocr():
    source = pymupdf.open()
    page = source.new_page(width=600, height=200)
    page.insert_text((40, 100), "SYNTHETIC LEAVE POLICY", fontsize=28)
    image = page.get_pixmap(dpi=200).tobytes("png")
    scanned = pymupdf.open()
    scanned.new_page(width=600, height=200).insert_image(pymupdf.Rect(0, 0, 600, 200),
                                                         stream=image)
    parsed = parse_document(scanned.tobytes(), "pdf")
    assert "LEAVE" in " ".join(block.text for block in parsed.blocks).upper()
