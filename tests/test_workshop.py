import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtCore import QTimer
from author_alchemy.app import *
from author_alchemy.digital import epub_bytes
from io import BytesIO
from zipfile import ZipFile
from xml.etree.ElementTree import fromstring
app=QApplication.instance() or QApplication([])

def test_drag():
    w=Studio()
    w.editor.setHtml('<p>Prologue</p><p>Chapter 1</p><p><i>First</i></p><p>Chapter 2</p><p>Second</p>')
    w.reorder([1,0])
    assert w.editor.toPlainText()=='Prologue\nChapter 2\nSecond\nChapter 1\nFirst'
    assert w.editor.document().lastBlock().begin().fragment().charFormat().fontItalic()
    w.editor.undo()
    assert w.editor.toPlainText().endswith('Second')

def test_book():
    w=Studio()
    w.editor.setPlainText('Chapter 1\nHello\nChapter 2\nGoodbye')
    w.book.update(recto=True,roman=True,odd='ODD',even='EVEN',footer='Footer',Comments='SECRET')
    d=fitz.open(stream=pdf_bytes(w.editor.document(),w.settings|w.book),filetype='pdf')
    assert [x[-1] for x in d.get_toc()]==[3,5]
    assert 'Chapter 2' in d[4].get_text().replace('\xa0',' ')
    assert 'Footer' in d[2].get_text()
    assert 'SECRET' not in ''.join(p.get_text() for p in d)

def test_epub():
    w=Studio()
    w.editor.setHtml('<p>Chapter 1 — A &amp; B</p><p><i>Hello</i></p>')
    with ZipFile(BytesIO(epub_bytes(w.editor.document(),dict(title='X & Y',Comments='SECRET')))) as z:
        assert z.namelist()[0]=='mimetype'
        for path in z.namelist()[1:]:
            fromstring(z.read(path))
            assert b'SECRET' not in z.read(path)
        assert b'<em>Hello</em>' in z.read('text.xhtml')
        assert b'Chapter 1' in z.read('nav.xhtml')

def test_style():
    w=Studio()
    w.editor.setPlainText('teh the the')
    w.toggle_live()
    w.marks()
    w.page_break()
    w.track()
    assert 'revision' in w.payload()['book']
    w.reset_session()
    assert not w.book

def test_original(tmp_path):
    from author_alchemy.original import patch_word
    src=tmp_path/'book.docx'
    doc=Document()
    doc.add_paragraph().add_run('Pearl').italic=True
    doc.add_table(rows=1,cols=1).cell(0,0).text='Pearl'
    doc.sections[0].header.paragraphs[0].text='Header'
    doc.save(src)
    data,n=patch_word(src,'Pearl','Gold')
    copy=Document(BytesIO(data))
    assert n==2 and copy.tables[0].cell(0,0).text=='Gold'
    assert copy.paragraphs[0].runs[0].italic
    assert Document(src).paragraphs[0].text=='Pearl'
    with ZipFile(src) as a,ZipFile(BytesIO(data)) as b:
        assert all(a.read(k)==b.read(k) for k in a.namelist() if k!='word/document.xml')

def test_new_dialogs():
    w=Studio()
    for f in [w.book_settings,w.ruler_dialog,w.spread,w.front,w.arrange]:
        QTimer.singleShot(40,lambda:app.activeModalWidget().reject())
        f()
