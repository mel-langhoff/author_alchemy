Author Alchemy 2.1.2: Norbert application icon and Create-Shortcut.ps1 for Windows desktop integration.

Read READ_ALOUD.md for the 2.1.1 offline narration feature.
Read OFFLINE.md first for 1.8. Start.cmd no longer downloads packages.
See NORBERT.md for the rebuilt sidebar, memory and optional local chat.

# Author Alchemy 1.7 Alpha

F11 opens full-screen reading. Use Next, Previous, Facing pages and zoom. Escape or F11 returns to editing. Measurements use selectable inches or centimeters and affect reading, preview and exports. New projects start with fixed sides and zero gutter. Older 1.0 projects retain mirrored sides.

    python -m venv .venv
    source .venv/Scripts/activate
    python -m pytest -q
    python -m author_alchemy

## Try a manuscript
Open Sample.txt. Save as a new .alchemy project with Ctrl+S. A subsequent save keeps one .bak copy. To restore, copy the backup to a new .alchemy filename. Ctrl+S saves your main file. See draft history below.

Use Edit > Bulk edit preview. Choose a rule and click Scan manuscript. Review the surrounding words, edit replacement cells and check rows. F7 checks English spelling with editable suggestions. Shift+F7 checks basic grammar. Ctrl+F finds one or all, Ctrl+H replaces one or all with confirmation for bulk changes. Grammar flags repeated words and possible a/an errors. Check dialogue punctuation manually. Ctrl+Z reverses one batch. Replacements inherit the first character's style.

Start headings with Chapter followed by digits, Roman numerals or English one through ten. The sidebar follows edits. Insert chapter uses the next count. Existing numbers are not renumbered. In Layout choose dimensions in inches, mirrored margins, gutter, contents and numbering. Ctrl+P previews the PDF with optional facing pages. Page one sits on the right. The editor itself scrolls continuously. PDF exports individual pages, counting contents from page one. Long contents labels may truncate and non-Latin characters in contents may render incorrectly.

Export to a fresh filename each time. DOCX uses Word fields. Open in Word and use Ctrl+A then F9 to populate contents. Word may paginate differently. DOCX imports only body paragraphs with basic direct styling. Tables, drawings, footnotes, links, tracked changes and other advanced content can be lost. PDF imports selectable text in approximate reading order. Scans need OCR elsewhere. Always compare with the original. Older projects open using new layout defaults.


Tested headlessly on Linux. Windows launcher and live Ollama still require validation.

## Draft history
Every 30 seconds changed, unsaved work gets a local snapshot. The newest three snapshots are kept (v2, v3, v4 after four writes). The timer skips unchanged drafts. File > Draft history and recovery opens a version as a separate unsaved project. Startup offers recovery after interrupted sessions. Use Ctrl+S to save a recovered copy under a fresh name. Manual saves are separate from snapshot history. The most recent 30 seconds may be lost.

Drafts including artwork remain locally after closing or discarding changes, under the Qt application-local data folder in AuthorAlchemy/Recovery. Keep independent backups. History stays on this computer. Save As shares the project history identifier. Avoid editing the same project in multiple windows.

## Cover
Choose Cover on the toolbar, select a PNG or JPEG, choose fit or crop and Apply. F11 shows it before page 1. The project embeds a preview up to 2000 pixels on its longest side. Keep original artwork for print. The cover is excluded from PDF and Word interiors.

## 1.5 author tools

- View switches live checks and invisible marks on or off. Right-click a word for suggestions and your project dictionary. Live English checks flag unfamiliar words, repeated words and potential a/an mistakes. They can flag intentional dialect.
- Format changes selected paragraphs, lists, highlighting and character styles. Copy format then select the destination and apply. Dialogue indentation targets paragraphs starting with a quotation mark or em dash. Select text first to narrow it.
- Insert adds embedded artwork, tables, web links, scene dividers, page breaks and manually numbered endnotes at the manuscript end. These are ordinary text notes. Native footnotes and independent section layouts are unfinished.
- Manuscript lets you drag chapters into order, then renumber via a separate command. Back up before major rearrangements. Bookmarks search for the original wording. Comments are quoted notes. Character, location, scene and timeline sheets are plain text. Start revision records one baseline. Review shows text differences and accepts or restores the whole session. Restoring also resets editor undo history.
- Edit > Bulk edit preview can limit a scan to one chapter. Save the current rule as a reusable project recipe. Review each suggestion before applying. Only one rule per recipe is stored.
- Publish includes draggable margins on a page diagram, trim presets, running heads, footer, front matter insertion, mock cover spread and preview guides. The spread uses an illustrative spine. The guides show trim and margins without bleed. PDF right-page starts and Roman contents numbering are optional. Inserted front matter is part of the manuscript body after generated contents. Review long headers and labels for overflow.
- File > Export EPUB creates a basic English reflowable EPUB with chapter navigation, inline images and emphasis. Check in an EPUB reader before release. Complex tables, lists, page layout and covers are not reproduced. No external EPUB validator has been run.
- For a targeted Word edit choose File > Replace in original DOCX copy. This operates directly on a separately chosen DOCX and writes a new file. Only case-sensitive matches contained in one body text node are replaced, including inside tables. Headers and footnotes remain unchanged. Review fields and revisions in Word. This tool does not merge edits from the open editor.
- Regular Word import/export rebuilds body paragraphs. Complex content can be omitted or flattened. Keep the source. Work in .alchemy and review exported copies. The private project and its backups include notes, revision content and artwork. Avoid sharing projects if you only intend to share the manuscript.
- Not included yet are full grammar analysis, individual tracked change decisions, automatic name consistency checks, native footnotes, fully automatic chapter renumbering, true print bleed and widow/orphan controls. Windows testing is pending.
