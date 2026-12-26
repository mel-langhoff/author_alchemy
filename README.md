# Author Alchemy — 0.1 development prototype

Transform words into gold.

## Run on Windows (Git Bash)

From the extracted project directory:
    
    python -m venv .venv
    source .venv/Scripts/activate
    python -m pip install -r requirements.txt
    python -m pytest
    python -m author_alchemy

If Python 3.14 has dependency-wheel problems, install Python 3.13 or 3.12 and create the environment using that interpreter.

## Implemented

- Alchemy-themed rich text editor (basic formatting and paragraph alignment)
- New projects, native .alchemy project saves, backups and unsaved-change protection
- TXT, DOCX and text-based PDF import as plain text; source files are untouched
- Basic separate DOCX and PDF export, with configurable uniform margins
- Chapter-heading detection and navigation
- Explicit opt-in bulk edits with side-by-side text preview
- Word count and character count

## Important limitations

This is a development prototype, not yet ready for production book formatting. Imports are text-only; complex layouts, tables, images and formatting are not preserved. Bulk edits flatten inline formatting; keep a backup. PDF is a draft US Letter export with configurable uniform margins (one-inch default). DOCX export carries basic text formatting only, not complex book layout. Chapter navigator is not a paginated table of contents. GUI has not been runtime-tested on Windows.

## Next milestones

1. Preserve DOCX run/paragraph styles and apply non-destructive bulk edits.
2. Configurable trim size, independent and mirrored margins, gutter, page numbers and facing-page preview.
3. Live table of contents, chapter styles, headers and footers.
4. Local spelling and grammar checks, OCR and booklet export.
5. Optional local chatbot with explicit tool permissions and operation previews.
6. Packaging and real-world testing with copies of manuscripts.
