"""Multi-format document ingestion (PDF, DOCX, TXT, CSV, XLSX) with cleaning and metadata."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from backend.core.config import get_settings
from backend.core.security import neutralize_untrusted_text
from rag.text_chunker import create_chunks

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_ORDER_ID_RE = re.compile(r"\b(?:invoice\s+)?order\s+id\s+(\d+)\b", re.IGNORECASE)


@dataclass
class ExtractedDocument:
    """Normalized extracted document representation."""

    filename: str
    file_type: str
    text: str
    content_hash: str
    word_count: int
    char_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    records: List[Dict[str, Any]] = field(default_factory=list)


def clean_extracted_text(text: str) -> str:
    """Clean control characters and excessive whitespace while preserving paragraphs."""
    cleaned = _CONTROL_CHARS_RE.sub(" ", text or "")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    joined = _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()
    return neutralize_untrusted_text(joined)


def compute_content_hash(data: bytes) -> str:
    """Compute SHA-256 hash of raw file content for duplicate detection."""
    return hashlib.sha256(data).hexdigest()


def _extract_pdf(data: bytes) -> tuple[str, Dict[str, Any]]:
    from pypdf import PdfReader

    pages: List[str] = []
    page_count = 0
    pypdf_error: Exception | None = None

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            decrypt_result = reader.decrypt("")
            if decrypt_result == 0:
                raise ValueError("PDF is password-protected and cannot be read without a password.")
        page_count = len(reader.pages)
        for page_num, page in enumerate(reader.pages, start=1):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                pages.append(f"[Page {page_num}]\n{page_text}")
    except ValueError:
        raise
    except Exception as exc:
        pypdf_error = exc

    if not pages:
        # Fallback to PyMuPDF (fitz) for PDFs with complex fonts/encodings or structures pypdf struggles with
        try:
            import fitz

            with fitz.open(stream=data, filetype="pdf") as pdf_doc:
                if pdf_doc.needs_pass:
                    raise ValueError("PDF is password-protected and cannot be read without a password.")
                page_count = len(pdf_doc)
                for page_num, page in enumerate(pdf_doc, start=1):
                    page_text = (page.get_text("text") or "").strip()
                    if page_text:
                        pages.append(f"[Page {page_num}]\n{page_text}")
        except ValueError:
            raise
        except Exception as fitz_exc:
            detail = str(pypdf_error or fitz_exc)
            raise ValueError(f"Failed to parse PDF document: {detail}") from fitz_exc

    return "\n\n".join(pages), {"page_count": page_count}


def _extract_docx(data: bytes) -> tuple[str, Dict[str, Any]]:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n\n".join(parts), {"paragraph_count": len(doc.paragraphs), "table_count": len(doc.tables)}


def _extract_txt(data: bytes) -> tuple[str, Dict[str, Any]]:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = data.decode(encoding)
            return text, {"encoding": encoding}
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), {"encoding": "utf-8-replace"}


def _extract_csv(data: bytes) -> tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    text_stream = io.StringIO(data.decode("utf-8-sig", errors="replace"))
    reader = csv.reader(text_stream)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return "", {"row_count": 0}, []

    header = [col.strip() for col in rows[0]]
    data_rows = rows[1:] if len(rows) > 1 else rows
    records: List[Dict[str, Any]] = []
    lines: List[str] = []

    is_standard_corpus = len(header) >= 3 and header[0].lower() == "text" and header[1].lower() == "label"
    for idx, row in enumerate(data_rows, start=1):
        if is_standard_corpus and len(row) >= 3:
            row_text = ",".join(row[:-2]).strip()
            row_label = row[-2].strip() or "csv_row"
        else:
            pairs = [
                f"{header[col_i] if col_i < len(header) else f'col_{col_i + 1}'}: {val.strip()}"
                for col_i, val in enumerate(row)
                if val.strip()
            ]
            row_text = " | ".join(pairs)
            row_label = "csv_row"

        if row_text:
            lines.append(row_text)
            records.append({"row_index": idx, "text": row_text, "label": row_label})

    return "\n".join(lines), {"row_count": len(records), "columns": header}, records


def _extract_xlsx(data: bytes) -> tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheet_names = list(wb.sheetnames)
    lines: List[str] = []
    records: List[Dict[str, Any]] = []

    for sheet_name in sheet_names:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(c).strip() if c is not None else f"col_{i+1}" for i, c in enumerate(rows[0])]
        for r_idx, row in enumerate(rows[1:], start=1):
            cells = [
                f"{headers[c_i] if c_i < len(headers) else f'col_{c_i+1}'}: {str(val).strip()}"
                for c_i, val in enumerate(row)
                if val is not None and str(val).strip()
            ]
            if cells:
                row_text = f"[{sheet_name}] " + " | ".join(cells)
                lines.append(row_text)
                records.append({"row_index": r_idx, "sheet": sheet_name, "text": row_text, "label": "spreadsheet"})

    wb.close()
    return "\n".join(lines), {"sheets": sheet_names, "row_count": len(records)}, records


def extract_document_content(filename: str, data: bytes) -> ExtractedDocument:
    """Extract and normalize text + metadata from PDF, DOCX, TXT, CSV, or XLSX bytes."""
    ext = Path(filename).suffix.lower()
    content_hash = compute_content_hash(data)
    records: List[Dict[str, Any]] = []

    if ext == ".pdf":
        raw_text, meta = _extract_pdf(data)
    elif ext == ".docx":
        raw_text, meta = _extract_docx(data)
    elif ext == ".txt":
        raw_text, meta = _extract_txt(data)
    elif ext == ".csv":
        raw_text, meta, records = _extract_csv(data)
    elif ext == ".xlsx":
        raw_text, meta, records = _extract_xlsx(data)
    else:
        raise ValueError(f"Unsupported file extension: {ext}")

    cleaned = clean_extracted_text(raw_text)
    words = cleaned.split()
    return ExtractedDocument(
        filename=filename,
        file_type=ext.lstrip("."),
        text=cleaned,
        content_hash=content_hash,
        word_count=len(words),
        char_count=len(cleaned),
        metadata=meta,
        records=records,
    )


def build_chunks_for_document(
    document_id: str,
    extracted: ExtractedDocument,
    category: str = "uploaded",
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> List[Dict[str, Any]]:
    """Build metadata-rich chunks using document-aware splitting."""
    settings = get_settings()
    eff_size = chunk_size or settings.chunk_size
    eff_overlap = overlap if overlap is not None else settings.chunk_overlap

    chunk_items: List[Dict[str, Any]] = []

    # Row-oriented documents (CSV/XLSX) preserve row granularity for accurate lookups
    if extracted.records:
        chunk_counter = 0
        for rec in extracted.records:
            rec_text = clean_extracted_text(rec["text"])
            if not rec_text:
                continue
            sub_chunks = create_chunks(rec_text, chunk_size=eff_size, overlap=eff_overlap)
            order_match = _ORDER_ID_RE.search(" ".join(rec_text.split()))
            for sub in sub_chunks:
                meta: Dict[str, Any] = {
                    "document_id": document_id,
                    "chunk_index": chunk_counter,
                    "source_name": extracted.filename,
                    "file_type": extracted.file_type,
                    "label": rec.get("label") or category,
                    "category": category,
                }
                if order_match:
                    meta["order_id"] = order_match.group(1)
                chunk_items.append(
                    {
                        "id": f"{document_id}_{chunk_counter}",
                        "text": sub,
                        "metadata": meta,
                    }
                )
                chunk_counter += 1
        return chunk_items

    # Paragraph-aware splitting for prose documents (PDF, DOCX, TXT)
    paragraphs = [p.strip() for p in extracted.text.split("\n\n") if p.strip()]
    merged_blocks: List[str] = []
    current_words: List[str] = []

    for para in paragraphs:
        p_words = para.split()
        if len(p_words) > eff_size:
            if current_words:
                merged_blocks.append(" ".join(current_words))
                current_words = []
            merged_blocks.extend(create_chunks(para, chunk_size=eff_size, overlap=eff_overlap))
        elif len(current_words) + len(p_words) <= eff_size:
            current_words.extend(p_words)
        else:
            if current_words:
                merged_blocks.append(" ".join(current_words))
            overlap_tail = current_words[-eff_overlap:] if eff_overlap > 0 else []
            current_words = overlap_tail + p_words

    if current_words:
        merged_blocks.append(" ".join(current_words))

    for idx, block in enumerate(merged_blocks):
        order_match = _ORDER_ID_RE.search(" ".join(block.split()))
        meta = {
            "document_id": document_id,
            "chunk_index": idx,
            "source_name": extracted.filename,
            "file_type": extracted.file_type,
            "label": category,
            "category": category,
        }
        if order_match:
            meta["order_id"] = order_match.group(1)
        chunk_items.append(
            {
                "id": f"{document_id}_{idx}",
                "text": block,
                "metadata": meta,
            }
        )

    return chunk_items
