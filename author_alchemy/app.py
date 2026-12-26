"""Author Alchemy 2.1.2 alpha — a Windows-first, offline editor prototype."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QAction, QFont, QTextCursor, QTextCharFormat, QTextDocument, QPageLayout, QPageSize
from PySide6.QtCore import QMarginsF
from PySide6.QtWidgets import (QApplication, QMainWindow, QTextEdit, QWidget, QHBoxLayout,
    QVBoxLayout, QLabel, QListWidget, QFileDialog, QMessageBox, QFontComboBox,
    QSpinBox, QToolBar, QInputDialog, QDialog, QCheckBox, QDialogButtonBox, QSplitter, QPushButton)
from PySide6.QtPrintSupport import QPrinter
from .engine import RULES, bulk_edit, chapters, read_manuscript, save_project, load_project

THEME = """
QWidget { background: #191610; color: #e8d9b6; font-size: 14px; }
QMenuBar, QToolBar, QMenu { background: #282219; }
QToolBar { spacing: 5px; padding: 6px; border: 0; }
QPushButton, QToolButton, QComboBox, QSpinBox { background: #352c20; border: 1px solid #75613b; padding: 5px; }
QPushButton:hover, QToolButton:hover { background: #51432b; }
QListWidget { background: #211c15; border: 1px solid #645333; }
QTextEdit { background: #f5e8cb; color: #231c12; border: 1px solid #b49b65; selection-background-color: #b08b45; }
QLabel#brand { color: #d4af37; font-size: 22px; font-weight: bold; }
"""

from .tools import Tools, DEFAULT
from .publishing import *

from .extras import Extras
from .workshop import Workshop
class Studio(Workshop,Extras,Tools,QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "app_icon.ico")))
        self.path = None
        self.settings = DEFAULT.copy()
        self.setWindowTitle("Author Alchemy — Untitled")
        self.resize(1200, 800)
        self.editor = QTextEdit()
        self.editor.setFont(QFont("Georgia", 13))
        self.editor.setPlaceholderText("Begin your manuscript…")
        self.editor.document().setModified(False)
        self.chapter_list = QListWidget()
        self.chapter_list.itemClicked.connect(self.jump_chapter)
        sidebar = QWidget()
        side = QVBoxLayout(sidebar)
        brand = QLabel("AUTHOR ALCHEMY")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addWidget(QLabel("The Grimoire · Chapters"))
        side.addWidget(self.chapter_list)
        new_chapter = QPushButton("Insert chapter heading")
        new_chapter.clicked.connect(self.insert_chapter)
        side.addWidget(new_chapter)
        splitter = QSplitter()
        splitter.addWidget(sidebar)
        splitter.addWidget(self.editor)
        splitter.setSizes([250, 950])
        self.setCentralWidget(splitter)
        self.editor.textChanged.connect(self.refresh)
        file = self.menuBar().addMenu("File")
        self.action(file, "New", self.new, "Ctrl+N")
        self.action(file, "Open / import", self.open, "Ctrl+O")
        self.action(file, "Save project", self.save, "Ctrl+S")
        self.action(file, "Save project as", lambda: self.save(True), "Ctrl+Shift+S")
        file.addSeparator()
        self.action(file, "Export DOCX", self.export_docx)
        self.action(file, "Export PDF", self.export_pdf)
        edit = self.menuBar().addMenu("Edit")
        self.action(edit, "Undo", self.editor.undo, "Ctrl+Z")
        self.action(edit, "Redo", self.editor.redo, "Ctrl+Y")
        self.action(edit, "Bulk edit preview", self.review)
        view=self.menuBar().addMenu("View")
        self.action(view,"Reading view",self.reading,"F11")
        layout_menu = self.menuBar().addMenu("Layout")
        self.action(layout_menu, "Page size and margins…", self.layout_options)
        self.action(layout_menu,"Print preview",self.preview,"Ctrl+P")
        self.action(edit,"Find",lambda:self.search(False),"Ctrl+F")
        self.action(edit,"Find and replace",lambda:self.search(True),"Ctrl+H")
        self.action(edit,"Check spelling",lambda:self.review("Spelling"),"F7")
        self.action(edit,"Check grammar",lambda:self.review("Grammar checks"),"Shift+F7")
        toolbar = QToolBar("Formatting")
        self.addToolBar(toolbar)
        self.action(toolbar,"Ask Norbert",lambda: self.norbert.setVisible(not self.norbert.isVisible()))
        self.action(toolbar,"Read",self.reading)
        self.action(toolbar,"Margins",self.layout_options)
        fonts = QFontComboBox()
        fonts.setCurrentFont(QFont("Georgia"))
        fonts.currentFontChanged.connect(self.editor.setCurrentFont)
        toolbar.addWidget(fonts)
        size = QSpinBox()
        size.setRange(8, 72)
        size.setValue(13)
        size.valueChanged.connect(self.editor.setFontPointSize)
        toolbar.addWidget(size)
        self.action(toolbar, "Bold", lambda: self.editor.setFontWeight(
            QFont.Weight.Normal if self.editor.fontWeight() >= QFont.Weight.Bold else QFont.Weight.Bold))
        self.action(toolbar, "Italic", lambda: self.editor.setFontItalic(not self.editor.fontItalic()))
        self.action(toolbar, "Underline", lambda: self.editor.setFontUnderline(not self.editor.fontUnderline()))
        for label, align in [("Left", Qt.AlignmentFlag.AlignLeft),
                             ("Center", Qt.AlignmentFlag.AlignHCenter),
                             ("Right", Qt.AlignmentFlag.AlignRight),
                             ("Justify", Qt.AlignmentFlag.AlignJustify)]:
            self.action(toolbar, label, lambda a=align: self.editor.setAlignment(a))
        self.init_extras()
        from .norbert import NorbertDock
        self.norbert = NorbertDock(self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.norbert)
        self.norbert.show()
        self.action(edit,"Ask Norbert",lambda: self.norbert.setVisible(not self.norbert.isVisible()),"Ctrl+K")
        from .read_aloud import ReadAloud
        self.listener=ReadAloud(self)
        self.action(view,"Read aloud…",self.listener.open_player,"Ctrl+Alt+R")
        self.setup_workshop(file,view,side)
        self.action(file,"Draft history and recovery",self.recover)
        self.action(view,"Cover preview",self.cover_dialog)
        self.action(toolbar,"Cover",self.cover_dialog)
        self.refresh()

    def action(self, parent, label, callback, shortcut=None):
        action = QAction(label, self)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(lambda _checked=False: callback())
        parent.addAction(action)

    def refresh(self):
        text = self.editor.toPlainText()
        self.chapter_list.clear()
        self.locations=[b.position() for b in blocks(self.editor.document()) if heading.match(b.text())]
        self.chapter_list.addItems([self.editor.document().findBlock(pos).text() for pos in self.locations])
        self.statusBar().showMessage(f"{len(text.split()):,} words · {len(text):,} characters")

    def jump_chapter(self, item):
        c=self.editor.textCursor()
        c.setPosition(self.locations[self.chapter_list.row(item)])
        self.editor.setTextCursor(c)
        self.editor.setFocus()

    def insert_chapter(self):
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        cursor.insertBlock()
        cursor.insertText(f"Chapter {len(self.locations) + 1}")
        cursor.insertBlock()
        self.editor.setTextCursor(cursor)

    def safe_to_replace(self):
        if not self.editor.document().isModified() and not self.extra_dirty:
            return True
        result = QMessageBox.question(self, "Unsaved work", "Save changes before continuing?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if result == QMessageBox.StandardButton.Save:
            return self.save()
        return result == QMessageBox.StandardButton.Discard

    def new(self):
        if self.safe_to_replace():
            self.clear_draft()
            self.reset_session()
            self.editor.clear()
            self.path = None
            self.settings = DEFAULT.copy()
            self.editor.document().setModified(False)
            self.setWindowTitle("Author Alchemy — Untitled")

    def open(self):
        if not self.safe_to_replace():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open or import", "", "Manuscripts (*.alchemy *.docx *.pdf *.txt)")
        if not path:
            return
        try:
            if Path(path).suffix.lower() == ".alchemy":
                data = load_project(path)
                self.clear_draft()
                self.reset_session(data["settings"].get("cover"),data["settings"].get("history_id"),data["settings"].get("unit","in"))
                self.editor.setHtml(data["html"])
                self.book=data["settings"].get("book",{})
                self.norbert.sync()
                self.settings = dict(DEFAULT,mirror=True) | {k:v for k,v in data.get("settings", {}).items() if k in DEFAULT}
                self.path = path
                self.editor.document().setModified(False)
            else:
                text = read_manuscript(path)
                if not text.strip() and Path(path).suffix.lower() == ".pdf":
                    raise ValueError("No selectable text found. Scanned PDFs require future OCR support.")
                if path.lower().endswith(".docx"):
                    self.editor.setHtml(import_word(path))
                else:
                    self.editor.setPlainText(text)
                self.clear_draft()
                self.reset_session()
                self.settings = DEFAULT.copy()
                self.path = None
                self.extra_dirty=True
                self.editor.document().setModified(True)
                QMessageBox.information(self, "Imported copy", "Body text imported. DOCX supports basic direct styling. Original document is unchanged; complex formatting, tables and images are not retained.")
            self.setWindowTitle(f"Author Alchemy — {Path(path).name}")
        except Exception as error:
            QMessageBox.critical(self, "Import failed", str(error))

    def save(self, as_new=False):
        path = None if as_new else self.path
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "Save project", "", "Alchemy projects (*.alchemy)")
        if not path:
            return False
        if not path.lower().endswith(".alchemy"):
            path += ".alchemy"
        try:
            save_project(path, self.editor.toHtml(), self.payload())
            self.clear_draft()
            self.extra_dirty=False
            self.indicator.setText("Project saved · autosave on")
            if getattr(self,"recovered_from",None):
                try:
                    (self.folder/(self.recovered_from.stem.split('-v')[0]+'.pending')).unlink(missing_ok=True)
                except OSError: pass
                self.recovered_from=None
            self.path = path
            self.editor.document().setModified(False)
            self.setWindowTitle(f"Author Alchemy — {Path(path).name}")
            return True
        except Exception as error:
            QMessageBox.critical(self, "Save failed", str(error))
            return False

    def bulk(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("The Crucible — bulk edit")
        dialog.resize(850, 500)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Preview operations on plain text. Applying will remove inline rich formatting."))
        boxes = [(key, QCheckBox(label)) for key, label in RULES.items()]
        original = self.editor.toPlainText()
        for key, box in boxes:
            layout.addWidget(box)
        pair = QSplitter()
        before = QTextEdit(original)
        after = QTextEdit(original)
        before.setReadOnly(True)
        after.setReadOnly(True)
        pair.addWidget(before)
        pair.addWidget(after)
        layout.addWidget(QLabel("Original (left) · Proposed result (right)"))
        layout.addWidget(pair)
        def update():
            after.setPlainText(bulk_edit(original, [key for key, box in boxes if box.isChecked()]))
        for key, box in boxes:
            box.toggled.connect(update)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() and original != after.toPlainText():
            if QMessageBox.question(self, "Apply bulk edit?", "This operation replaces the manuscript as plain text. Continue?") == QMessageBox.StandardButton.Yes:
                cursor = self.editor.textCursor()
                cursor.beginEditBlock()
                cursor.select(QTextCursor.SelectionType.Document)
                cursor.insertText(after.toPlainText())
                cursor.endEditBlock()

    def export_docx(self):
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        path, _ = QFileDialog.getSaveFileName(self, "Export a separate DOCX", "", "Word documents (*.docx)")
        if not path:
            return
        if not path.lower().endswith(".docx"):
            path += ".docx"
        try:
            doc = Document()
            configure(doc,self.settings | self.book)
            block = self.editor.document().begin()
            while block.isValid():
                para = doc.add_paragraph(style="Heading 1" if heading.match(block.text()) else "Normal")
                fmt_block=block.blockFormat()
                para.paragraph_format.first_line_indent=Pt(fmt_block.textIndent()*.75)
                if fmt_block.lineHeightType()==1:para.paragraph_format.line_spacing=fmt_block.lineHeight()/100
                if fmt_block.pageBreakPolicy().value:para.paragraph_format.page_break_before=True
                if block.textList():
                    para.style="List Number" if block.textList().format().style().value==-4 else "List Bullet"
                alignment = block.blockFormat().alignment()
                if alignment & Qt.AlignmentFlag.AlignHCenter:
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif alignment & Qt.AlignmentFlag.AlignRight:
                    para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif alignment & Qt.AlignmentFlag.AlignJustify:
                    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                iterator = block.begin()
                while not iterator.atEnd():
                    fragment = iterator.fragment()
                    if fragment.isValid():
                        fmt = fragment.charFormat()
                        if fmt.isImageFormat():
                            from io import BytesIO
                            import base64
                            pic=fmt.toImageFormat()
                            if not pic.name().startswith("data:image/"):raise ValueError("Reinsert images via Insert > Image.")
                            para.add_run().add_picture(BytesIO(base64.b64decode(pic.name().split(",",1)[1])),width=Inches(pic.width()/96))
                            iterator+=1
                            continue
                        run = para.add_run(fragment.text())
                        run.bold = fmt.fontWeight() >= QFont.Weight.Bold
                        run.italic = fmt.fontItalic()
                        run.underline = fmt.fontUnderline()
                        font = fmt.font()
                        if font.family():
                            run.font.name = font.family()
                        if fmt.fontPointSize() > 0:
                            run.font.size = Pt(fmt.fontPointSize())
                    iterator += 1
                block = block.next()
            from io import BytesIO
            buf=BytesIO()
            doc.save(buf)
            with open(path,"xb") as dest: dest.write(buf.getvalue())
            QMessageBox.information(self, "Exported", "Basic DOCX copy exported. In Word, press Ctrl+A then F9 to update fields.")
        except Exception as error:
            QMessageBox.critical(self, "Export failed", str(error))

    def export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF", "", "PDF documents (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            data=pdf_bytes(self.editor.document(),self.settings | self.book)
            with fitz.open(stream=data,filetype='pdf') as check:
                if check.metadata.get('subject')=='Author Alchemy text recovery':
                    if QMessageBox.question(self,'PDF text recovery','Some pages needed simplified fonts. Check the exported proof for spacing and emphasis. Save this copy?')!=QMessageBox.Yes:return
            with open(path,'xb') as dest: dest.write(data)
            QMessageBox.information(self,'Exported','PDF copy saved.')
        except Exception as exc:
            QMessageBox.warning(self,'Export failed',str(exc))

    def closeEvent(self, event):
        if self.safe_to_replace():
            self.listener.reset()
            self.norbert.cancel()
            self.norbert.runtime.stop()
            self.clock.stop()
            self.clear_draft()
            event.accept()
        else:
            event.ignore()

def main():
    # Set the Windows shell identity before Qt creates any windows.
    if sys.platform == "win32":
        import ctypes
        set_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        set_id.argtypes = [ctypes.c_wchar_p]
        set_id.restype = ctypes.c_long
        result = set_id("AuthorAlchemy.Desktop.Norbert")
        if result < 0:
            import warnings
            warnings.warn(f"Could not set Windows taskbar identity: {result}")
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "app_icon.ico")))
    app.setStyleSheet(THEME)
    window = Studio()
    window.show()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(100,lambda:window.recover(True))
    sys.exit(app.exec())
