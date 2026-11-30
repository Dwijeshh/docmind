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


def test_docx_extracts_tables_in_document_order():
    document = Document()
    document.add_heading("Benefits", level=1)
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Annual leave"
    table.cell(0, 1).text = "20 days"
    document.add_paragraph("Requests need approval.")
    data = BytesIO()
    document.save(data)
    parsed = parse_document(data.getvalue(), "docx")
    assert "Annual leave | 20 days" in parsed.blocks[1].text
    assert parsed.blocks[1].locator == "table 1 row 1"
    assert parsed.blocks[2].text == "Requests need approval."


def test_pdf_retains_real_page_number():
    document = pymupdf.open()
    first = document.new_page()
    first.insert_text((72, 72), "LEAVE POLICY")
    first.insert_text((72, 92), "Synthetic policy text for page one")
    document.new_page().insert_text((72, 72), "Synthetic policy text for page two")
    parsed = parse_document(document.tobytes(), "pdf", ocr_min_chars=1)
    assert {block.page_number for block in parsed.blocks} == {1, 2}
    assert all(block.section == "LEAVE POLICY" for block in parsed.blocks)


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
