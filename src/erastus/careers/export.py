"""Write a resume as plain text and a minimal .docx, standard library only (SPEC rule 23).

The .docx is three parts in a zip: [Content_Types].xml, _rels/.rels and word/document.xml.
One paragraph per line, bold headings, Calibri, US Letter with 1 inch margins, single column,
no tables (CareerOneStop Formatting). Zip timestamps are fixed so the same input gives the
same bytes. Files are mode 0600 because a resume holds personal contact details.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from .data import load

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>"
)
RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>'
)
LIST = re.compile(r"^\s*(?:[-*+]|\d{1,2}[.)])\s+")
XML_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _inline(s: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", s)
    s = re.sub(r"(\*\*|__)(.+?)\1", r"\2", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"\1", s)
    s = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"\1", s)
    return s.replace("`", "").strip()


def parse(markdown: str) -> tuple[list[dict], list[dict]]:
    """Markdown to lines: {"kind": heading|bullet|text|blank, "level", "text"}."""
    lines: list[dict] = []
    flags: list[dict] = []
    for raw in markdown.splitlines():
        s = raw.rstrip()
        if not s.strip():
            if lines and lines[-1]["kind"] != "blank":
                lines.append({"kind": "blank", "level": 0, "text": ""})
            continue
        if m := re.match(r"^\s*(#{1,6})\s+(.*)$", s):
            lines.append({"kind": "heading", "level": len(m.group(1)), "text": _inline(m.group(2).rstrip("# "))})
        elif s.lstrip().startswith("|"):
            cells = [c.strip() for c in s.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            lines.append({"kind": "text", "level": 0, "text": " | ".join(_inline(c) for c in cells if c)})
            if not any(f["message"].startswith("A table") for f in flags):
                flags.append({"level": "info", "message": "A table was turned into plain lines. Tables often break ATS parsing.",
                              "cite": "CareerOneStop Resume Guide, Formatting, Layout"})
        elif LIST.match(s):
            lines.append({"kind": "bullet", "level": 0, "text": _inline(LIST.sub("", s, count=1))})
        else:
            lines.append({"kind": "text", "level": 0, "text": _inline(s)})
    while lines and lines[-1]["kind"] == "blank":
        lines.pop()
    while lines and lines[0]["kind"] == "blank":
        lines.pop(0)
    return lines, flags


def to_text(lines: list[dict]) -> str:
    return "\n".join(("- " + ln["text"]) if ln["kind"] == "bullet" else ln["text"] for ln in lines) + "\n"


def document_xml(lines: list[dict]) -> str:
    e = load("guidance")["export"]
    font = e["font"]
    out = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W}"><w:body>']
    for ln in lines:
        if ln["kind"] == "blank":
            out.append("<w:p/>")
            continue
        text = ("\u2022 " + ln["text"]) if ln["kind"] == "bullet" else ln["text"]
        size = e["body_half_points"]
        bold = ""
        if ln["kind"] == "heading":
            bold = "<w:b/>"
            size = e["name_half_points"] if ln["level"] == 1 else e["heading_half_points"]
        rpr = f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>{bold}<w:sz w:val="{size}"/></w:rPr>'
        out.append(f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{escape(XML_BAD.sub("", text))}</w:t></w:r></w:p>')
    m = e["margin_twips"]
    out.append(f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="{m}" w:right="{m}" w:bottom="{m}" '
               f'w:left="{m}" w:header="720" w:footer="720" w:gutter="0"/><w:cols w:space="720"/></w:sectPr></w:body></w:document>')
    return "".join(out)


def docx_bytes(lines: list[dict]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELS), ("word/document.xml", document_xml(lines))):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data.encode("utf-8"))
    return buf.getvalue()


def _home(home: str | os.PathLike | None) -> Path:
    base = Path(home) if home else Path(os.environ.get("ERASTUS_HOME") or Path.home() / ".local/share/erastus")
    return base.expanduser() / "careers"


def _write(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(path, 0o600)


def export(markdown: str, path: str, overwrite: bool = False, home: str | os.PathLike | None = None) -> dict:
    if not isinstance(markdown, str) or not markdown.strip():
        return {"error": "resume_markdown must be the finished resume as Markdown text."}
    if not isinstance(path, str) or not path.strip():
        return {"error": "path must be a file name like resume-jane-doe (no extension needed)."}
    p = Path(path.strip()).expanduser()
    if not p.is_absolute():
        p = _home(home) / p
    if p.suffix.lower() in (".txt", ".docx", ".md"):
        p = p.with_suffix("")
    if not p.name or p.name in (".", ".."):
        return {"error": "path must end in a file name, like resume-jane-doe."}
    txt, docx = p.with_name(p.name + ".txt"), p.with_name(p.name + ".docx")
    existing = [str(f) for f in (txt, docx) if f.exists()]
    if existing and not overwrite:
        return {"error": f"{existing} already exist. Pick another path or set overwrite to true."}
    lines, flags = parse(markdown)
    p.parent.mkdir(parents=True, exist_ok=True)
    _write(txt, to_text(lines).encode("utf-8"))
    _write(docx, docx_bytes(lines))
    return {"ok": True, "txt": str(txt), "docx": str(docx),
            "paragraphs": len(lines), "headings": sum(1 for ln in lines if ln["kind"] == "heading"), "flags": flags,
            "say": "Open the .docx in Word or LibreOffice and check it before sending. Save as PDF unless the posting asks for another format."}
