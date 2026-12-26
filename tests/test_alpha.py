import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QLineEdit
from author_alchemy.app import *
from author_alchemy.tools import suggestions
from PySide6.QtCore import QTimer
app=QApplication.instance() or QApplication([])

def test_word(tmp_path,monkeypatch):
    d=Document()
    d.add_paragraph('Chapter 1')
    d.add_paragraph().add_run('😀 Hello  darling').italic=True
    d.save(tmp_path/'in.docx')
    w=Studio()
    w.editor.setHtml(import_word(tmp_path/'in.docx'))
    original=w.editor.toPlainText()
    apply_changes(w.editor,suggestions(original,'Spacing'))
    out=tmp_path/'out.docx'
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a:(str(out),''))
    monkeypatch.setattr(QMessageBox,'information',lambda *a:None)
    monkeypatch.setattr(QMessageBox,'critical',lambda *a: (_ for _ in ()).throw(Exception(a[-1])))
    w.export_docx()
    doc=Document(out)
    assert doc.paragraphs[-1].text=='😀 Hello darling'
    assert doc.paragraphs[-1].runs[-1].italic
    assert 'TOC' in doc._element.xml
    assert 'PAGE' in doc.sections[0].footer._element.xml
    w.editor.undo()
    assert w.editor.toPlainText()==original

def test_pdf():
    w=Studio()
    w.editor.setPlainText('Chapter 1\n'+'abc '*10000+'\nChapter 2')
    d=fitz.open(stream=pdf_bytes(w.editor.document(),DEFAULT),filetype='pdf')
    assert sum(p.get_text().count('abc') for p in d)==10000
    assert d.get_toc()[-1][-1]==len(d)
    assert 'Chapter 2' in d[-1].get_text().replace('\xa0',' ')
    assert d[0].rect.width==432

def test_dialogs():
    w=Studio()
    w.editor.setPlainText('Chapter 1\n"Hello  Mel"')
    for action in (w.preview,w.layout_options,w.review):
        QTimer.singleShot(50,lambda:app.activeModalWidget().reject())
        action()

def test_proof():
    assert suggestions('teh','Spelling')
    assert suggestions('the the','Grammar checks')
    assert len(suggestions('"Hello"','Dialogue quotes'))==2

def test_reader():
    w=Studio()
    w.editor.setPlainText('A full page of words. '*1500)
    seen=[]
    def check():
        d=app.activeModalWidget()
        try:
            d.findChild(QCheckBox).click()
            next(b for b in d.findChildren(QPushButton) if b.text()=='Next').click()
            seen.append(d.findChild(QSpinBox).value())
        finally: d.reject()
    QTimer.singleShot(80,check)
    w.reading()
    assert seen==[2]

def test_margins():
    w=Studio()
    w.editor.setPlainText('Test '*3000)
    for mirror in (False,True):
        s=dict(DEFAULT,inside=1.2,outside=.55,top=.85,bottom=1.1,mirror=mirror,numbers=False)
        d=fitz.open(stream=pdf_bytes(w.editor.document(),s),filetype='pdf')
        for page,x in [(0,1.2),(1,.55 if mirror else 1.2)]:
            words=d[page].get_text('words')
            assert abs(min(a[0] for a in words)-72*x)<3
            assert min(a[1] for a in words)>72*.85-3
            assert max(a[3] for a in words)<72*7.9+3
        doc=Document()
        configure(doc,s)
        assert ('mirrorMargins' in doc.settings.element.xml)==mirror
        assert [round(getattr(doc.sections[0],k+'_margin').inches,2) for k in ('left','right','top','bottom')]==[1.2,.55,.85,1.1]

def test_find_replace(monkeypatch):
    w=Studio()
    w.editor.setPlainText('Red red blue')
    monkeypatch.setattr(QMessageBox,'question',lambda *args:QMessageBox.Yes)
    def execute():
        d=app.activeModalWidget()
        try:
            fields=d.findChildren(QLineEdit)
            fields[0].setText('red')
            fields[1].setText('green')
            buttons={b.text():b for b in d.findChildren(QPushButton)}
            for name in ['Find all','Next','Replace','Replace all']: buttons[name].click()
        finally: d.reject()
    QTimer.singleShot(20,execute)
    w.search(True)
    assert w.editor.toPlainText()=='green green blue'
    w.editor.undo()
    assert w.editor.toPlainText()=='green red blue'

def test_history(tmp_path,monkeypatch):
    from author_alchemy import extras
    w=Studio()
    w.folder=tmp_path
    w.reset_session()
    assert w.clock.interval()==30000
    for i in range(1,5):
        w.editor.setPlainText('draft '+str(i))
        w.editor.document().setModified(True)
        w.clock.timeout.emit()
        w.snapshot()
    assert [p.stem.split('-')[-1] for p in w.history()]==['v2','v3','v4']
    assert len(list(tmp_path.glob('*.pending')))==1
    other=Studio()
    other.folder=tmp_path
    other.reset_session()
    monkeypatch.setattr(extras.QInputDialog,'getItem',lambda *args:(next(x for x in args[3] if x.endswith('v2')),True))
    other.recover(True)
    assert other.editor.toPlainText()=='draft 2' and other.path is None
    def fail(*args): raise OSError('disk full')
    monkeypatch.setattr(extras,'save_project',fail)
    w.editor.insertPlainText('more')
    w.snapshot()
    assert 'failed' in w.indicator.text()
    assert 'draft 4' in load_project(w.history()[-1])['html']
    w.clear_draft()
    assert len(w.history())==3 and not list(tmp_path.glob('*.pending'))
    other.reset_session(history_id=w.payload()["history_id"])
    assert other.version==4

def test_cover(tmp_path,monkeypatch):
    from author_alchemy.extras import cover_pix,QPixmap
    img=QPixmap(80,40)
    img.fill(Qt.red)
    path=str(tmp_path/'cover.png')
    img.save(path)
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a:(path,''))
    w=Studio()
    w.folder=tmp_path
    w.reset_session()
    def choose():
        d=app.activeModalWidget()
        buttons={b.text():b for b in d.findChildren(QPushButton)}
        buttons['Choose image'].click()
        buttons['Apply'].click()
    QTimer.singleShot(30,choose)
    w.cover_dialog()
    w.snapshot()
    data=load_project(w.history()[0])['settings']['cover']
    assert cover_pix(data,60,90).toImage().pixelColor(1,1).name()=='#ffffff'
    assert cover_pix(dict(data,crop=True),60,90).toImage().pixelColor(1,1).name()=='#ff0000'
    QTimer.singleShot(50,lambda:app.activeModalWidget().reject())
    w.reading()

def test_units():
    from PySide6.QtWidgets import QComboBox,QDoubleSpinBox
    w=Studio()
    seen=[]
    def switch():
        d=app.activeModalWidget()
        units=d.findChild(QComboBox)
        boxes=d.findChildren(QDoubleSpinBox)
        units.setCurrentIndex(1)
        seen.append(boxes[0].value())
        boxes[2].setValue(2)
        units.setCurrentIndex(0)
        units.setCurrentIndex(1)
        seen.append(boxes[2].value())
        d.accept()
    QTimer.singleShot(30,switch)
    w.layout_options()
    assert seen==[15.24,2]
    assert w.settings['inside']==2/2.54 and w.settings['width']==6
    assert w.payload()['unit']=='cm'
