import os,json
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from author_alchemy.app import Studio,QApplication,QFileDialog
from author_alchemy.familiar import respond,messages
from PySide6.QtCore import QObject,Signal
from PySide6.QtGui import QTextCursor
app=QApplication.instance() or QApplication([])

def ask(d,q):
    d.entry.setText(q)
    d.submit()

def test_memory(tmp_path,monkeypatch):
    w=Studio()
    d=w.norbert
    w.path=str(tmp_path/'project.alchemy')
    d.tone.setCurrentText('Gentle')
    ask(d,'Call me Mel')
    ask(d,'Remember that Banjo guards the castle')
    assert w.save()
    w.new()
    assert 'Banjo' not in d.chat.toPlainText()
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a:(str(tmp_path/'project.alchemy'),''))
    w.open()
    ask(d,'what do you remember?')
    assert d.state['tone']=='Gentle'
    assert 'Banjo' in d.state['history'][-1][1]
    assert d.state['name']=='Mel'
    assert w.editor.toPlainText()==''

def test_tools():
    w=Studio()
    d=w.norbert
    ask(d,'check spelling and grammar')
    assert d.choice.count()==2
    ask(d,'export PDF')
    assert d.choice.currentData()=='pdf'
    assert not d.bird.pix.isNull()
    for state in ['thinking','happy','sleep','ready']:
        d.mood(state)
        assert not d.bird.grab().isNull()
    for i in range(23):ask(d,'hello')
    assert len(d.state['history'])==40

class Reply(QObject):
    finished=Signal()
    def abort(self): self.finished.emit()
    def readAll(self):return b'{"message":{"content":"A raven speaks."}}'

class Local:
    def post(self,req,data):
        assert req.url().toString()=='http://127.0.0.1:11434/api/chat'
        self.data=json.loads(data)
        self.reply=Reply()
        return self.reply

def test_chat(monkeypatch):
    w=Studio()
    d=w.norbert
    d.net=Local()
    w.editor.setPlainText('selected PRIVATE')
    c=w.editor.textCursor()
    c.setPosition(8,QTextCursor.KeepAnchor)
    w.editor.setTextCursor(c)
    from PySide6.QtNetwork import QNetworkRequest
    from PySide6.QtCore import QUrl
    monkeypatch.setattr(d.runtime,'start',lambda:None)
    monkeypatch.setattr(d.runtime,'request',lambda endpoint:QNetworkRequest(QUrl('http://127.0.0.1:11434/api/'+endpoint)))
    d.runtime.models=['example']
    d.models_found(d.runtime.models)
    d.ai.setChecked(True)
    d.attach.setChecked(True)
    ask(d,'Review')
    assert 'selected' in str(d.net.data) and 'PRIVATE' not in str(d.net.data)
    d.net.reply.finished.emit()
    assert 'A raven speaks.' in d.chat.toPlainText()
    ask(d,'Go on')
    assert 'selected' not in str(d.net.data) and 'A raven speaks.' in str(d.net.data)
    w.reset_session()
    assert d.pending is None and 'A raven speaks.' not in d.chat.toPlainText()
