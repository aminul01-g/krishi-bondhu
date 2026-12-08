"""Document parsing to plain text.

Supported: PDF (pypdf when installed), DOCX (stdlib zip/XML — no extra dep),
TXT, Markdown, CSV, XLSX (openpyxl when installed, else stdlib zip/XML),
HTML (BeautifulSoup), JSON.
Unsupported/corrupt inputs raise :class:`DocumentParseError` with a safe message.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
import xml.etree.ElementTree as ET

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown", ".csv", ".xlsx", ".html", ".htm", ".json"}
EXTENSION_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".html": "text/html",
    ".htm": "text/html",
    ".json": "application/json",
}


class DocumentParseError(ValueError):
    pass


def extension_of(filename: str | None, mime_type: str | None = None) -> str:
    name = (filename or "").lower()
    for ext in SUPPORTED_EXTENSIONS:
        if name.endswith(ext):
            return ext
    if mime_type:
        for ext, mime in EXTENSION_MIME.items():
            if mime.startswith(mime_type.split(";")[0].strip()):
                return ext
    return ""


def _parse_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise DocumentParseError(
            "PDF parsing requires the 'pypdf' package. Install it (see backend/requirements.txt) to ingest PDFs."
        )
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as exc:
        raise DocumentParseError(f"Could not parse PDF: {exc.__class__.__name__}") from None
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if not text:
        raise DocumentParseError("PDF contained no extractable text (it may be scanned/image-only)")
    return text


def _parse_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            xml = zf.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise DocumentParseError("File is not a valid DOCX document") from None
    root = ET.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [t.text or "" for t in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)
    return "\n\n".join(paragraphs)


def _parse_xlsx(data: bytes) -> str:
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        lines: list[str] = []
        for ws in wb.worksheets:
            lines.append(f"# Sheet: {ws.title}")
            for row in ws.iter_rows(values_only=True):
                values = ["" if c is None else str(c) for c in row]
                if any(values):
                    lines.append(", ".join(values))
        return "\n".join(lines)
    except ImportError:
        return _parse_xlsx_stdlib(data)


def _parse_xlsx_stdlib(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            shared: list[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                for si in root.iter(f"{ns}si"):
                    shared.append("".join(t.text or "" for t in si.iter(f"{ns}t")))
            sheet_names = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            lines: list[str] = []
            for sheet in sheet_names:
                root = ET.fromstring(zf.read(sheet))
                ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                lines.append(f"# Sheet: {sheet}")
                for row in root.iter(f"{ns}row"):
                    cells = []
                    for c in row.iter(f"{ns}c"):
                        v = c.find(f"{ns}v")
                        inline = c.find(f"{ns}is")
                        if v is not None and v.text is not None:
                            if c.get("t") == "s":
                                try:
                                    cells.append(shared[int(v.text)])
                                except (ValueError, IndexError):
                                    cells.append(v.text)
                            else:
                                cells.append(v.text)
                        elif inline is not None:
                            cells.append("".join(t.text or "" for t in inline.iter(f"{ns}t")))
                    if cells and any(cells):
                        lines.append(", ".join(cells))
            return "\n".join(lines)
    except (zipfile.BadZipFile, ET.ParseError, KeyError):
        raise DocumentParseError("File is not a valid XLSX workbook") from None


def parse_document(data: bytes, filename: str | None = None, mime_type: str | None = None) -> str:
    ext = extension_of(filename, mime_type)
    if not data:
        raise DocumentParseError("Uploaded file is empty")
    if ext == ".pdf":
        return _parse_pdf(data)
    if ext == ".docx":
        return _parse_docx(data)
    if ext == ".xlsx":
        return _parse_xlsx(data)
    if ext == ".csv":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DocumentParseError("CSV file is not valid UTF-8 text") from None
        reader = csv.reader(io.StringIO(text))
        return "\n".join(", ".join(row) for row in reader if any(row))
    if ext == ".json":
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise DocumentParseError("File is not valid JSON") from None
        return json.dumps(parsed, ensure_ascii=False, indent=2)
    if ext in (".html", ".htm"):
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(data, "html.parser")
            for tag in soup(["script", "style"]):
                tag.decompose()
            return soup.get_text(separator="\n")
        except ImportError:  # pragma: no cover
            raise DocumentParseError("HTML parsing requires beautifulsoup4") from None
    if ext in (".txt", ".md", ".markdown"):
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DocumentParseError("Text file is not valid UTF-8") from None
    raise DocumentParseError(
        f"Unsupported document format '{ext or mime_type or 'unknown'}'. Supported: PDF, DOCX, TXT, Markdown, CSV, XLSX, HTML, JSON."
    )
