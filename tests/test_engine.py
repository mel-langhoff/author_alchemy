import unittest
import tempfile
from pathlib import Path
from author_alchemy.engine import bulk_edit, chapters, save_project, load_project, read_manuscript

class EngineTests(unittest.TestCase):
    def test_unselected_rules_preserve_text(self):
        original = "Hi  there...\n"
        self.assertEqual(bulk_edit(original, []), original)

    def test_selected_changes(self):
        self.assertEqual(bulk_edit("Hi  there...  ", ["spaces", "ellipsis", "trailing"]), "Hi there…")

    def test_four_dots_unchanged(self):
        self.assertEqual(bulk_edit("Wait....", ["ellipsis"]), "Wait....")

    def test_chapters(self):
        self.assertEqual(chapters("Chapter 1\nText\n chapter two\n"), ["Chapter 1", "chapter two"])

    def test_project_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "book.alchemy"
            save_project(path, "<p>First</p>", {"margin": 1})
            save_project(path, "<p>Second</p>", {"margin": 1})
            self.assertEqual(load_project(path)["html"], "<p>Second</p>")
            self.assertEqual(load_project(path.with_suffix(".alchemy.bak"))["html"], "<p>First</p>")

    def test_text_import(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "book.txt"
            path.write_text("Hello", encoding="utf-8")
            self.assertEqual(read_manuscript(path), "Hello")

    def test_docx_import(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "book.docx"
            document = Document()
            document.add_paragraph("Chapter 1")
            document.add_paragraph("Hello")
            document.save(path)
            self.assertEqual(read_manuscript(path), "Chapter 1\nHello")

if __name__ == "__main__":
    unittest.main()
