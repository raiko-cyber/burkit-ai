"""Агент-парсер: загрузка ТЗ (md/txt/docx/pdf) и выделение атомарных требований."""
from __future__ import annotations

import html
import io
import re
import zipfile
from pathlib import Path

from .models import Document, Requirement

ID_PATTERN = r"(?:FR|NFR|SEC|BR|UC|REQ|ФТ|НФТ|ТР|ИБ)-\d+(?:\.\d+)*"
ID_RE = re.compile(r"^\s*(?:[-*•]\s*)?\**\[?(" + ID_PATTERN + r")\]?\**\s*[.:)\]—–-]?\s*", re.I)
MODAL_RE = re.compile(r"(должн|необходимо|обязан|требуется|следует|не допускается|запрещ|"
                      r"\bможет\b|\bмогут\b|обеспечива|\bshall\b|\bmust\b)", re.I)
HEADING_MD = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
HEADING_NUM = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+([А-ЯЁA-Z][^:]{1,90})$")
GLOSSARY_RE = re.compile(r"глоссар|термин|сокращен|определени", re.I)


def decode_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_bytes(filename: str, raw: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".docx":
        return _read_docx(raw)
    if ext == ".pdf":
        return _read_pdf(io.BytesIO(raw))
    return decode_bytes(raw)


def load_text(path: str | Path) -> str:
    p = Path(path)
    return load_bytes(p.name, p.read_bytes())


def _read_docx(raw: bytes) -> str:
    """Чтение .docx без внешних зависимостей (WordprocessingML)."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        text = "".join(re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", p, flags=re.S))
        text = html.unescape(text).strip()
        if not text:
            continue
        style = re.search(r'<w:pStyle w:val="([^"]+)"', p)
        if style and re.search(r"heading|заголовок|^\d$", style.group(1), re.I):
            level = re.search(r"(\d)", style.group(1))
            text = "#" * int(level.group(1) if level else 1) + " " + text
        elif "<w:numPr>" in p:
            text = "- " + text
        lines.append(text)
    return "\n".join(lines)


def _read_pdf(src) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise RuntimeError("Для чтения PDF установите пакет: pip install pypdf") from e
    reader = PdfReader(src)
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _clean(line: str) -> str:
    line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line)
    line = line.replace("**", "").replace("__", "")
    return line.strip()


def parse_text(text: str, source: str = "", title: str | None = None) -> Document:
    lines = text.splitlines()
    sections: list[str] = []
    reqs: list[Requirement] = []
    current = ""
    seen: dict[str, int] = {}
    auto = 0
    doc_title = title

    for no, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or re.fullmatch(r"[|\-:\s]+", line):
            continue
        md = HEADING_MD.match(line)
        if md:
            heading = md.group(2).strip()
            if doc_title is None and len(md.group(1)) == 1:
                doc_title = heading
            current = heading
            sections.append(heading)
            continue
        idm = ID_RE.match(line)
        if not idm and HEADING_NUM.match(line) and not MODAL_RE.search(line) and not line.endswith("."):
            current = line
            sections.append(line)
            continue
        if doc_title is None:
            doc_title = line[:120]

        if idm:
            rid = idm.group(1).upper()
            body = _clean(line[idm.end():])
            dup_of = ""
            if rid in seen:
                seen[rid] += 1
                dup_of = rid
                rid = f"{rid}#{seen[rid]}"
            else:
                seen[rid] = 1
            reqs.append(Requirement(rid, body, current, no, True, dup_of))
        elif MODAL_RE.search(line) and not GLOSSARY_RE.search(current):
            auto += 1
            reqs.append(Requirement(f"AUTO-{auto:03d}", _clean(line), current, no, False))

    return Document(
        title=doc_title or Path(source).stem or "Техническое задание",
        source=source,
        sections=sections,
        requirements=reqs,
        full_text=text,
        lines=lines,
    )


def parse_file(path: str | Path) -> Document:
    return parse_text(load_text(path), source=str(path))
