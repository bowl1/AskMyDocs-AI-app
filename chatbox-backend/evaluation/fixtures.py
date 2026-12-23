"""加载仓库保留的原始 PDF，并核验其指纹、页数和参考标注。"""
import json
import hashlib
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).parent
DEFAULT_DATASET = ROOT / "real"


def document_bytes(document, dataset_root=DEFAULT_DATASET):
    # 外部 PDF 必须位于数据集目录内，且内容与参考标注绑定的指纹一致。
    root = Path(dataset_root).resolve()
    path = (root / document["pdf"]).resolve()
    if not path.is_relative_to(root):
        raise ValueError("PDF path must stay inside the dataset directory")
    if not path.is_file():
        raise ValueError(f"Missing local PDF: {document['filename']}. See dataset README.")
    data = path.read_bytes()
    if not data.startswith(b"%PDF-") or hashlib.sha256(data).hexdigest() != document["sha256"]:
        raise ValueError(f"PDF fingerprint mismatch: {document['filename']}")
    if len(PdfReader(BytesIO(data)).pages) != document["page_count"]:
        raise ValueError("PDF page count mismatch")
    return data


def load_dataset(dataset_root=DEFAULT_DATASET):
    root = Path(dataset_root)
    corpus = json.loads((root / "corpus.json").read_text())
    dataset = json.loads((root / "cases.json").read_text())
    filenames = {}
    for doc in corpus["documents"]:
        document_bytes(doc, root)
        filenames[doc["filename"]] = doc["page_count"]
        mapping = doc.get("page_map")
        if mapping is not None:
            if (len(mapping) != doc["page_count"] or
                    [item["pdf_page"] for item in mapping] != list(range(1, doc["page_count"] + 1)) or
                    any(item["original_pdf_page"] < 1 for item in mapping)):
                raise ValueError("Invalid excerpt page mapping")
    ids = {doc["id"] for doc in corpus["documents"]}
    seen = set()
    for case in dataset["cases"]:
        if case["id"] in seen:
            raise ValueError("Duplicate case ID")
        seen.add(case["id"])
        if not set(case["document_ids"]) <= ids:
            raise ValueError("Unknown document scope")
        if bool(case["evidence"]) != case["answerable"]:
            raise ValueError("Answerability conflicts with evidence")
        for ref in case["evidence"]:
            if ref["source"] not in filenames or not 1 <= ref["page"] <= filenames[ref["source"]]:
                raise ValueError("Invalid reference page")
    return corpus, dataset


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Export the fixed evaluation documents as readable PDFs")
    parser.add_argument("--output", required=True)
    parser.add_argument("--dataset-dir", default=str(DEFAULT_DATASET))
    args = parser.parse_args()
    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=True)
    corpus, _ = load_dataset(args.dataset_dir)
    for document in corpus["documents"]:
        (destination / document["filename"]).write_bytes(document_bytes(document, args.dataset_dir))
    print(f"Exported {len(corpus['documents'])} PDFs to {destination}")
