import pytest
from langchain_core.documents import Document
from evaluation.fixtures import document_bytes, load_dataset
from langchain_runner import summarize, vectorstore
from langchain_runner.tables import extract_tables, table_chunks


def doc(text, order=0, page=1, **extra):
    return Document(page_content=text, metadata={"document_id": "paper", "session_id": "alice",
        "chunk_order": order, "page": page, "source": "paper.pdf", **extra})


@pytest.fixture(scope="module")
def paper_tables():
    corpus, _ = load_dataset()
    return extract_tables(document_bytes(next(item for item in corpus["documents"] if item["id"] == "thesis")))


def test_side_by_side_tables_keep_cells_and_captions_separate(paper_tables):
    train, test, central = paper_tables[12]
    assert train.startswith("Table 6: Train-set") and test.startswith("Table 7: Test-set")
    assert "DRS-auto | 7 | 0.0157 | 0.122 | 0.084 | 0.688" in train
    assert "DRS-auto | 7 | 0.0179 | 0.130 | 0.088 | 0.699" in test
    assert "Centralized LSTM | Test | 0.006159 | 0.078483 | 0.049881 | 0.905096" in central


def test_captions_below_tables_and_superscripts(paper_tables):
    assert paper_tables[8][0].startswith("Table 2: Wall-clock training time")
    assert "Total | 130" in paper_tables[8][0]
    assert any("10^7" in chunk for chunk in paper_tables[14])


def test_bordered_table_without_caption():
    # 手写最小 PDF：2x2 边框表格，不依赖额外的 PDF 生成库。
    lines = "".join(f"{x} 100 m {x} 160 l S\n" for x in (50, 150, 250)) + "".join(f"50 {y} m 250 {y} l S\n" for y in (100, 130, 160))
    text = "".join(f"BT /F1 12 Tf {x} {y} Td ({value}) Tj ET\n" for x, y, value in
                   [(60, 140, "Item"), (160, 140, "Price"), (60, 110, "Rent"), (160, 110, "950")])
    stream = lines + text
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    data, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n{body}\nendobj\n"
    start = len(data)
    data += "xref\n0 6\n0000000000 65535 f \n" + "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    data += f"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF"
    assert extract_tables(data.encode()) == {1: ["Table\nItem | Price\nRent | 950"]}


def test_unreadable_pdf_does_not_raise():
    assert extract_tables(b"not a pdf") == {}


def test_long_table_repeats_caption_and_header():
    chunks = table_chunks({"caption": "Table 1: X", "header": ["A", "B"], "rows": [[str(i), "y" * 50] for i in range(40)]})
    assert len(chunks) > 1
    assert all(chunk.startswith("Table 1: X\nA | B\n") and len(chunk) <= 800 for chunk in chunks)


def test_table_chunks_are_not_merged_with_text_or_summarized(monkeypatch):
    table = doc("Table 7: T\nA | B\n1 | 2", 1, kind="table")
    docs = [doc("Some body text.", 0, kind="text"), table]
    monkeypatch.setattr(vectorstore, "session_docs", lambda *args: docs)
    assert [item.page_content for item in vectorstore.expand_context([table], "alice")] == [table.page_content]
    assert "Table 7" not in vectorstore.expand_context([docs[0]], "alice")[0].page_content
    monkeypatch.setattr(summarize, "session_docs", lambda *args: docs)
    monkeypatch.setattr(summarize, "summarize_docs", lambda docs, *args: (docs, []))
    assert summarize.summarize_all_docs("English", "Formal", "alice") == ([docs[0]], 1, [])
