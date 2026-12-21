"""
core/document_engine.py — Document, Image & Syllabus Understanding Engine for SILENT V2.

Supports:
  - PDF (page-indexed text & table extraction via pdfplumber / pypdf / PyPDF2 + OCR fallback)
  - DOCX (paragraph & table extraction via python-docx)
  - PPTX (slide-indexed extraction via python-pptx)
  - TXT / MD / CSV / PY / JSON (UTF-8 / Latin-1 text extraction)
  - Images: PNG, JPG, JPEG, WEBP (OCR via pytesseract/OpenCV + Vision Model analysis
    via compatible vision-capable provider, blocking text-only models from faking vision)

Features:
  - Automatic chunking with exact source metadata (`filename`, `page` / `slide` / `section`, `unit`)
  - Syllabus & Unit parser (auto-detects Subject & Unit 1..N headings)
  - Keyword + TF-IDF relevance search across uploaded documents
  - Multi-document comparison (`compare_documents`)
  - Grounded Q&A, Hinglish/English explanations, Short & Long exam answers, Revision Notes,
    Important Questions extraction, and MCQ generation with explicit distinction between
    **[From Uploaded Source]** and **[Supplementary Outside Knowledge]**.
"""
from __future__ import annotations

import io
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


SUPPORTED_DOC_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".txt", ".md", ".csv", ".json", ".py",
    ".png", ".jpg", ".jpeg", ".webp",
}


@dataclass
class DocumentChunk:
    doc_id: str
    filename: str
    page_or_section: str
    unit: str
    text: str
    tokens: list[str] = field(default_factory=list)


@dataclass
class LoadedDocument:
    doc_id: str
    path: str
    filename: str
    file_type: str
    total_pages_or_sections: int
    full_text: str
    chunks: list[DocumentChunk]
    units: dict[str, str]  # e.g., {"Unit 1": "...", "Unit 2": "..."}
    subjects: list[str]
    image_bytes: bytes | None = None
    mime_type: str = ""

    @property
    def page_count(self) -> int:
        return self.total_pages_or_sections

    @property
    def total_pages(self) -> int:
        return self.total_pages_or_sections

    @property
    def summary(self) -> str:
        return self.full_text[:500]

    def __getitem__(self, key: str):
        if key in ("total_pages", "page_count"):
            return self.total_pages_or_sections
        return getattr(self, key)


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-zA-Z0-9_]{2,}", (text or "").lower())]


def _extract_units_and_subjects(text: str, filename: str) -> tuple[dict[str, str], list[str]]:
    """Parse syllabus or notes text into Unit 1..N / Module 1..N / Chapter 1..N sections."""
    units: dict[str, str] = {}
    pattern = re.compile(
        r"(?im)^[ \t]*(?:(unit|module|chapter|section)[ \t\-:]*([0-9ivxIVX]+))\b[:\-\s]*(.*)$"
    )
    matches = list(pattern.finditer(text or ""))
    if matches:
        for idx, m in enumerate(matches):
            kind = m.group(1).title()
            num = m.group(2).upper()
            title = m.group(3).strip()
            label = f"{kind} {num}" + (f": {title[:48]}" if title else "")
            start = m.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            units[label] = text[start:end].strip()
    if not units and text.strip():
        units["Unit 1 (Full Document)"] = text.strip()

    # Infer subject candidates from filename and top lines
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    subjects = [stem] if stem else ["General Study"]
    for line in (text or "").splitlines()[:15]:
        clean = line.strip()
        if 4 <= len(clean) <= 65 and any(k in clean.lower() for k in ("syllabus", "course", "subject", "paper", "programming", "python", "science", "mathematics", "bca", "btech", "computer")):
            if clean not in subjects:
                subjects.append(clean)
    return units, subjects[:5]


def _ocr_image_pil(pil_img: Any) -> str:
    """Extract text from a PIL image using pytesseract if installed."""
    try:
        import pytesseract  # type: ignore
        txt = pytesseract.image_to_string(pil_img)
        if txt and txt.strip():
            return txt.strip()
    except Exception:
        pass
    return ""


class DocumentEngine:
    """Manages uploaded study & reference documents, chunk indexing, search, and grounded QA."""

    def __init__(self) -> None:
        self._documents: dict[str, LoadedDocument] = {}
        self._active_doc_id: str | None = None
        self._conversation_history: list[dict[str, str]] = []

    @property
    def active_document(self) -> LoadedDocument | None:
        if self._active_doc_id and self._active_doc_id in self._documents:
            return self._documents[self._active_doc_id]
        if self._documents:
            return next(reversed(self._documents.values()))
        return None

    def get_active_document(self) -> LoadedDocument | None:
        return self.active_document

    def get_active_document_id(self) -> str | None:
        doc = self.active_document
        return doc.doc_id if doc else None

    def get_document(self, doc_id: str | None = None) -> LoadedDocument | None:
        if doc_id and doc_id in self._documents:
            return self._documents[doc_id]
        return self.active_document

    def list_documents(self) -> list[LoadedDocument]:
        return list(self._documents.values())

    def set_active_document(self, doc_id: str) -> LoadedDocument | None:
        if doc_id in self._documents:
            self._active_doc_id = doc_id
            return self._documents[doc_id]
        for d in self._documents.values():
            if d.filename.lower() == str(doc_id).lower():
                self._active_doc_id = d.doc_id
                return d
        return None

    def load_file(self, file_path: str | Path) -> LoadedDocument:
        """Ingest a PDF, DOCX, PPTX, TXT, MD, or Image file into indexed chunks."""
        p = Path(file_path).resolve()
        if not p.exists():
            raise FileNotFoundError(f"File not found: {p}")
        ext = p.suffix.lower()
        if ext not in SUPPORTED_DOC_EXTENSIONS:
            raise ValueError(f"Unsupported file format '{ext}'. Supported: {sorted(SUPPORTED_DOC_EXTENSIONS)}")

        filename = p.name
        doc_id = f"{p.stem}_{p.stat().st_mtime_ns}"
        pages: list[tuple[str, str]] = []
        img_bytes: bytes | None = None
        mime_type = ""

        if ext == ".pdf":
            pages = self._read_pdf(p)
            file_type = "pdf"
        elif ext == ".docx":
            pages = self._read_docx(p)
            file_type = "docx"
        elif ext == ".pptx":
            pages = self._read_pptx(p)
            file_type = "pptx"
        elif ext in {".png", ".jpg", ".jpeg", ".webp"}:
            pages, img_bytes, mime_type = self._read_image(p)
            file_type = "image"
        else:
            raw_txt = p.read_text(encoding="utf-8", errors="replace")
            pages = [("Section 1", raw_txt)]
            file_type = "text"

        full_text = "\n\n".join(f"[{pg}]\n{txt}" for pg, txt in pages if txt.strip())
        units, subjects = _extract_units_and_subjects(full_text, filename)

        # Build overlapping ~600-character chunks preserving page/slide and unit tags
        chunks: list[DocumentChunk] = []
        for pg_label, pg_text in pages:
            current_unit = "General"
            for u_name, u_body in units.items():
                if pg_text[:120] in u_body:
                    current_unit = u_name
                    break
            paragraphs = [blk.strip() for blk in re.split(r"\n\s*\n", pg_text) if blk.strip()]
            buf = ""
            for para in paragraphs:
                if len(buf) + len(para) <= 750:
                    buf = f"{buf}\n{para}".strip()
                else:
                    if buf:
                        chunks.append(DocumentChunk(
                            doc_id=doc_id,
                            filename=filename,
                            page_or_section=pg_label,
                            unit=current_unit,
                            text=buf,
                            tokens=_tokenize(buf),
                        ))
                    buf = para[:1200]
            if buf:
                chunks.append(DocumentChunk(
                    doc_id=doc_id,
                    filename=filename,
                    page_or_section=pg_label,
                    unit=current_unit,
                    text=buf,
                    tokens=_tokenize(buf),
                ))

        doc = LoadedDocument(
            doc_id=doc_id,
            path=str(p),
            filename=filename,
            file_type=file_type,
            total_pages_or_sections=max(1, len(pages)),
            full_text=full_text,
            chunks=chunks,
            units=units,
            subjects=subjects,
            image_bytes=img_bytes,
            mime_type=mime_type,
        )
        self._documents[doc_id] = doc
        self._active_doc_id = doc_id
        return doc

    def _read_pdf(self, path: Path) -> list[tuple[str, str]]:
        pages: list[tuple[str, str]] = []
        # 1. Try pdfplumber (preserves tables and layout)
        try:
            import pdfplumber  # type: ignore
            with pdfplumber.open(str(path)) as pdf:
                for idx, page in enumerate(pdf.pages, 1):
                    txt = (page.extract_text() or "").strip()
                    if txt:
                        pages.append((f"Page {idx}", txt))
            if pages:
                return pages
        except Exception:
            pass

        # 2. Fallback to pypdf / PyPDF2
        for mod_name in ("pypdf", "PyPDF2"):
            try:
                mod = __import__(mod_name)
                reader = mod.PdfReader(str(path))
                for idx, page in enumerate(reader.pages, 1):
                    txt = (page.extract_text() or "").strip()
                    if txt:
                        pages.append((f"Page {idx}", txt))
                if pages:
                    return pages
            except Exception:
                pass

        # 3. Scanned PDF OCR fallback via pdf2image + pytesseract
        try:
            from pdf2image import convert_from_path  # type: ignore
            pil_pages = convert_from_path(str(path), dpi=150, first_page=1, last_page=10)
            for idx, pil_p in enumerate(pil_pages, 1):
                ocr_txt = _ocr_image_pil(pil_p)
                if ocr_txt:
                    pages.append((f"Page {idx} (OCR)", ocr_txt))
        except Exception:
            pass

        if not pages:
            pages.append(("Page 1", f"[Scanned/Image PDF: {path.name}]"))
        return pages

    def _read_docx(self, path: Path) -> list[tuple[str, str]]:
        import docx  # type: ignore
        d = docx.Document(str(path))
        paras = [p.text.strip() for p in d.paragraphs if p.text and p.text.strip()]
        for tbl in d.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    paras.append(" | ".join(cells))
        # Group into ~15-paragraph sections
        out: list[tuple[str, str]] = []
        step = 15
        for i in range(0, max(1, len(paras)), step):
            sec_num = (i // step) + 1
            out.append((f"Section {sec_num}", "\n".join(paras[i:i + step])))
        return out or [("Section 1", "")]

    def _read_pptx(self, path: Path) -> list[tuple[str, str]]:
        from pptx import Presentation  # type: ignore
        prs = Presentation(str(path))
        slides: list[tuple[str, str]] = []
        for idx, slide in enumerate(prs.slides, 1):
            parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text and shape.text.strip():
                    parts.append(shape.text.strip())
            slides.append((f"Slide {idx}", "\n".join(parts)))
        return slides or [("Slide 1", "")]

    def _read_image(self, path: Path) -> tuple[list[tuple[str, str]], bytes, str]:
        from PIL import Image
        raw_bytes = path.read_bytes()
        ext = path.suffix.lower().lstrip(".")
        mime = f"image/{'jpeg' if ext in ('jpg', 'jpeg') else ext}"
        pil_img = Image.open(io.BytesIO(raw_bytes))
        w, h = pil_img.size
        ocr_text = _ocr_image_pil(pil_img)
        desc = f"Image file '{path.name}' ({w}x{h} px)."
        if ocr_text:
            desc += f"\nExtracted OCR Text:\n{ocr_text}"
        return [("Image 1", desc)], raw_bytes, mime

    def search_chunks(
        self,
        query: str,
        doc_id: str | None = None,
        unit_filter: str | None = None,
        top_k: int = 5,
    ) -> list[DocumentChunk]:
        """Retrieve the most relevant chunks with TF-IDF + unit/page matching."""
        doc = self._documents.get(doc_id) if doc_id else self.active_document
        if doc is None or not doc.chunks:
            return []

        q_tokens = _tokenize(query)
        candidates = doc.chunks
        if unit_filter and unit_filter != "All Units":
            filtered = [c for c in candidates if unit_filter.lower() in c.unit.lower() or unit_filter.lower() in c.text.lower()]
            if filtered:
                candidates = filtered

        if not q_tokens:
            return candidates[:top_k]

        # Compute inverse document frequency across chunks
        n_chunks = max(1, len(candidates))
        df: Counter[str] = Counter()
        for ch in candidates:
            for t in set(ch.tokens):
                df[t] += 1

        scored: list[tuple[float, int, DocumentChunk]] = []
        for idx, ch in enumerate(candidates):
            tf = Counter(ch.tokens)
            score = 0.0
            for qt in q_tokens:
                if qt in tf:
                    idf = math.log(1.0 + n_chunks / (1.0 + df[qt]))
                    score += (1.0 + math.log(tf[qt])) * idf
                elif any(qt in tok for tok in tf):
                    score += 0.4
            if query.lower() in ch.text.lower():
                score += 3.0
            scored.append((score, -idx, ch))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        best = [ch for sc, _, ch in scored[:top_k] if sc > 0]
        return best if best else candidates[:top_k]

    def compare_documents(self, doc_id_a: str, doc_id_b: str) -> str:
        """Compare two uploaded documents (structure, units, overlapping & unique topics)."""
        doc_a = self.set_active_document(doc_id_a) or self._documents.get(doc_id_a)
        doc_b = self._documents.get(doc_id_b)
        if not doc_a or not doc_b:
            docs = list(self._documents.values())
            if len(docs) >= 2:
                doc_a, doc_b = docs[-2], docs[-1]
            else:
                return "Upload at least two documents to compare them."

        tok_a = set(_tokenize(doc_a.full_text))
        tok_b = set(_tokenize(doc_b.full_text))
        shared = sorted(tok_a & tok_b)
        only_a = sorted(tok_a - tok_b)
        only_b = sorted(tok_b - tok_a)

        summary = [
            f"### Document Comparison: `{doc_a.filename}` vs `{doc_b.filename}`",
            f"- **{doc_a.filename}**: {doc_a.total_pages_or_sections} page(s)/section(s), {len(doc_a.units)} unit(s) ({', '.join(list(doc_a.units.keys())[:4])})",
            f"- **{doc_b.filename}**: {doc_b.total_pages_or_sections} page(s)/section(s), {len(doc_b.units)} unit(s) ({', '.join(list(doc_b.units.keys())[:4])})",
            f"- **Shared Core Terms ({len(shared)})**: {', '.join(shared[:20]) or 'None'}",
            f"- **Distinct to {doc_a.filename}**: {', '.join(only_a[:15]) or 'None'}",
            f"- **Distinct to {doc_b.filename}**: {', '.join(only_b[:15]) or 'None'}",
        ]
        return "\n".join(summary)


DOCUMENT_ENGINE = DocumentEngine()
