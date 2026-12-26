import os,pytest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from author_alchemy.app import Studio,QApplication
from author_alchemy.gatekeeper import validate,propose,apply_approved
app=QApplication.instance() or QApplication([])

@pytest.mark.parametrize('raw',['{"tools":["delete"]}','{"tools":["split"],"path":"book"}','{"tools":["split","split"]}','{}','not json','{"tools":["find","split","preview","spacing","grammar"]}'])
def test_reject(raw):
    with pytest.raises(ValueError):validate(raw)

def test_split(tmp_path):
    w=Studio()
    w.folder=tmp_path
    w.reset_session()
    w.editor.setHtml('<p>😀 Jane paused. <i>“Wait,”</i> she said. "Why?"</p>')
    doc=w.editor.document()
    before=doc.toPlainText()
    proposal=propose(before)
    assert proposal.after=='😀 Jane paused.\n“Wait,” she said.\n"Why?"'
    assert propose(before,isolate=True).after=='😀 Jane paused.\n“Wait,”\nshe said.\n"Why?"'
    apply_approved(w,[proposal],doc.revision())
    assert doc.toPlainText()==proposal.after
    assert doc.find('Wait').charFormat().fontItalic()
    assert w.history()
    doc.undo()
    assert doc.toPlainText()==before

def test_block(monkeypatch):
    w=Studio()
    w.editor.setPlainText('She said "Yes."')
    d=w.editor.document()
    p=propose(d.toPlainText())
    monkeypatch.setattr(w,'snapshot',lambda:None)
    with pytest.raises(RuntimeError):apply_approved(w,[p],d.revision())
    with pytest.raises(ValueError):apply_approved(w,[p],-1)
    assert d.toPlainText()==p.before
    assert propose('A “broken quote') is None
    assert validate('{"tools":["split","grammar"]}')==['split','grammar']

def test_dialog_and_plan(monkeypatch):
    from PySide6.QtCore import QTimer,QUrl
    from PySide6.QtNetwork import QNetworkRequest
    from PySide6.QtWidgets import QListWidget
    from test_familiar import Local
    w=Studio()
    d=w.norbert
    w.editor.setPlainText('He said “Wait.”')
    d.entry.setText('Put dialogue on separate lines')
    d.submit()
    assert d.choice.currentData()=='split'
    seen=[]
    def inspect():
        window=app.activeModalWidget()
        seen.append(window.findChild(QListWidget).count())
        window.reject()
    QTimer.singleShot(40,inspect)
    d.execute()
    assert seen==[1]
    d.net=Local()
    monkeypatch.setattr(d.runtime,'start',lambda:None)
    monkeypatch.setattr(d.runtime,'request',lambda x:QNetworkRequest(QUrl('http://127.0.0.1:11434/api/chat')))
    d.ai.setChecked(True)
    d.runtime.models=['other','qwen3:8b']
    d.models_found(d.runtime.models)
    d.plan.setChecked(True)
    d.entry.setText('split dialogue')
    d.submit()
    assert d.net.data['model']=='qwen3:8b'
    assert 'Wait' not in str(d.net.data)
    import json
    d.net.reply.readAll=lambda:json.dumps({'message':{'content':'{"tools":["split"]}'}}).encode()
    d.net.reply.finished.emit()
    assert d.choice.currentData()=='split'
    assert w.editor.toPlainText()=='He said “Wait.”'
