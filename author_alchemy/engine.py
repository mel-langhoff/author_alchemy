"""Pure manuscript operations, independent of the GUI."""
from pathlib import Path
import json
import re
import tempfile
import os

RULES = {
    "spaces": "Collapse repeated spaces (including indentation)",
    "ellipsis": "Convert three dots to an ellipsis",
    "blank": "Reduce runs of 3+ blank lines",
    "trailing": "Remove trailing horizontal whitespace",
}

def bulk_edit(text, rules):
    """Only apply explicitly selected rules. Return edited text."""
    if "spaces" in rules:
        text = re.sub(r" {2,}", " ", text)
    if "ellipsis" in rules:
        text = re.sub(r"(?<!\.)\.{3}(?!\.)", "…", text)
    if "blank" in rules:
        text = re.sub(r"\n{4,}", "\n\n\n", text)
    if "trailing" in rules:
        text = re.sub(r"[ \t]+(?=\n|$)", "", text)
    return text

def chapters(text):
    """Find standalone lines beginning with Chapter plus a number or word."""
    return [line.strip() for line in text.splitlines()
            if re.match(r"^\s*chapter\s+\S+", line, flags=re.I)]

def read_manuscript(path):
    path = Path(path)
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".docx":
        from docx import Document
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    if path.suffix.lower() == ".pdf":
        import pymupdf as fitz
        with fitz.open(path) as document:
            return "\n\n".join(page.get_text(sort=True).rstrip() for page in document)
    raise ValueError("Unsupported import format")

def save_project(path, html, settings):
    """Write atomically, and preserve the previous project as a backup."""
    path = Path(path)
    contents = json.dumps({"version": 1, "html": html, "settings": settings},
                          ensure_ascii=False, indent=2)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".bak")
        backup.write_bytes(path.read_bytes())
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".alchemy-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(contents)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def load_project(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != 1 or not isinstance(data.get("html"), str):
        raise ValueError("Invalid or unsupported Author Alchemy project.")
    return data
