import re
from io import BytesIO
from zipfile import ZipFile

from defusedxml import ElementTree
from fastapi import HTTPException
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024


def pages(filename: str, content: bytes):
    if filename.lower().endswith(".pdf") and content.startswith(b"%PDF-"):
        pdf = PdfReader(BytesIO(content))
        if pdf.is_encrypted or len(pdf.pages) > 80:
            raise ValueError
        for number, page in enumerate(pdf.pages, 1):
            yield number, page.extract_text()
    elif filename.lower().endswith(".docx"):
        with ZipFile(BytesIO(content)) as archive:
            if len(archive.infolist()) > 1000 or sum(i.file_size for i in archive.infolist()) > 25_000_000:
                raise ValueError
            if any(i.lower().endswith("vbaproject.bin") for i in archive.namelist()):
                raise ValueError
            root = ElementTree.fromstring(archive.read("word/document.xml"), forbid_dtd=True)
            if not root.tag.endswith("}document"):
                raise ValueError
            yield None, "\n".join("".join(t.text or "" for t in p.iterfind(".//{*}t"))
                                  for p in root.iterfind(".//{*}p"))
    else:
        raise ValueError


def split_document(filename: str, content: bytes):
    chunks = []
    try:
        for page, raw in pages(filename, content):
            text = " ".join(raw.replace("\x00", "").split())
            start = 0
            while start < len(text):
                end = min(len(text), start + 480)
                if end < len(text):
                    boundaries = list(re.finditer(r"[。！？]|[.!?]\s", text[start + 240:end]))
                    if boundaries:
                        end = start + 240 + boundaries[-1].end()
                chunks.append((page, text[start:end]))
                if len(chunks) > 128:
                    raise ValueError
                if end == len(text):
                    break
                start = end - 64
    except Exception as exc:
        raise HTTPException(422, "Invalid or protected document, or over 80 pages / 128 passages.") from exc
    if not chunks:
        raise HTTPException(422, "No text found. Use a text PDF or DOCX. Scans need OCR first.")
    return chunks
