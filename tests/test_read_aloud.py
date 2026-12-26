import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtCore import QObject,Signal,QEventLoop,QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QTextCursor
from author_alchemy.app import Studio
from author_alchemy.read_aloud import ReadAloud, WindowsSpeech, chunks, spoken_scope

app=QApplication.instance() or QApplication([])

class FakeSpeech(QObject):
    voices_ready=Signal(list,str)
    event=Signal(str,str,str)
    failed=Signal(str)
    def __init__(self):
        super().__init__()
        self.ready=False
        self.sent=[]
        self.stops=0
    def start(self):
        self.ready=True
        self.voices_ready.emit(['Local voice'],'Local voice')
    def speak(self, token,text,voice,rate):
        self.sent.append((token,text,voice,rate))
        return True
    def pause(self,token):
        self.event.emit('PAUSED',token,'')
        return True
    def resume(self,token):
        self.event.emit('RESUMED',token,'')
        return True
    def shutdown(self):
        self.ready=False
        self.stops+=1

def test_chunks_and_scope():
    w=Studio()
    w.editor.setPlainText('Prologue 😀\nChapter 1\nOne.\nChapter 2\nTwo.')
    c=w.editor.textCursor()
    c.setPosition(w.locations[1])
    w.editor.setTextCursor(c)
    assert spoken_scope(w.editor,w.locations,'Current chapter')=='Chapter 2\nTwo.'
    assert spoken_scope(w.editor,w.locations,'From cursor')=='Chapter 2\nTwo.'
    c.movePosition(QTextCursor.End,QTextCursor.KeepAnchor)
    w.editor.setTextCursor(c)
    assert spoken_scope(w.editor,w.locations,'Selected text')=='Chapter 2\nTwo.'
    text='😀 The raven reads. '*150+'\n'+'X'*900+' '+ 'Final note.'
    assert ' '.join(chunks(text)).split()==text.split()

def test_controls_and_progress():
    w=Studio()
    w.editor.setPlainText('Chapter 1\nFirst paragraph.\nSecond paragraph.')
    backend=FakeSpeech()
    r=ReadAloud(w,backend)
    r.play()
    assert backend.sent[0][1]=='Chapter 1'
    assert backend.sent[0][2]=='Local voice'
    r.toggle_pause()
    assert r.paused
    r.toggle_pause()
    assert not r.paused
    old=r.token
    backend.event.emit('DONE',old,'')
    assert backend.sent[-1][1]=='First paragraph.'
    backend.event.emit('DONE',old,'')
    assert r.progress.value()==1
    r.stop()
    assert not r.active and backend.stops==1
    backend.event.emit('DONE',r.token or old,'')
    assert len(backend.sent)==2
    r.play()
    while r.active:
        backend.event.emit('DONE',r.token,'')
    assert r.progress.value()==3 and r.status.text()=='Finished reading.'
    assert w.editor.toPlainText()=='Chapter 1\nFirst paragraph.\nSecond paragraph.'

def test_norbert_and_switch_book(monkeypatch):
    w=Studio()
    w.listener.backend.shutdown()
    d=w.norbert
    d.entry.setText('Norbert, read the book to me')
    d.submit()
    assert d.choice.currentData()=='read_aloud'
    assert not w.listener.active
    seen=[]
    monkeypatch.setattr(w.listener,'open_player',lambda:seen.append(True))
    d.execute()
    assert seen==[True]
    r=ReadAloud(w,FakeSpeech())
    w.listener=r
    w.editor.setPlainText('Secret manuscript')
    r.play()
    assert r.active
    w.reset_session()
    assert not r.active and not r.parts and not r.current.toPlainText()

def test_private_process_protocol(tmp_path,monkeypatch):
    # Simulated desktop voice worker tests real QProcess I/O without audio hardware.
    import sys
    script=tmp_path/'voice.py'
    script.write_text("""import sys,base64
def e(t): return base64.b64encode(t.encode()).decode()
print('VOICE\\t'+e('Test voice'),flush=True)
print('DEFAULT\\t'+e('Test voice'),flush=True)
print('READY',flush=True)
for line in sys.stdin:
    fields=line.rstrip('\\n').split('\\t')
    if fields[0]=='SPEAK':
        assert base64.b64decode(fields[4]).decode()=='Hello 😀'
        print('DONE\\t'+fields[1],flush=True)
""", encoding="utf-8")
    backend=WindowsSpeech()
    monkeypatch.setattr(backend,'command',lambda:(sys.executable,[str(script)]))
    loop=QEventLoop()
    outcomes=[]
    def speak(voices,default):
        assert voices==['Test voice'] and default=='Test voice'
        backend.speak('a','Hello 😀',default,0)
    backend.voices_ready.connect(speak)
    backend.event.connect(lambda kind,token,message:(outcomes.append((kind,token)),loop.quit()))
    QTimer.singleShot(5000,loop.quit)
    try:
        backend.start()
        loop.exec()
        assert outcomes==[('DONE','a')]
    finally:
        backend.shutdown()

def test_pause_between_passages(monkeypatch):
    w=Studio()
    w.editor.setPlainText('One.\nTwo.')
    b=FakeSpeech()
    r=ReadAloud(w,b)
    r.play()
    # Simulate speech completing before the native pause command is acknowledged.
    monkeypatch.setattr(b,'pause',lambda token:True)
    r.toggle_pause()
    b.event.emit('DONE',r.token,'')
    assert r.paused and r.token is None and len(b.sent)==1
    r.toggle_pause()
    assert b.sent[-1][1]=='Two.' and not r.paused
    r.stop()

def test_voice_sample_and_missing_engine():
    w=Studio()
    w.editor.setPlainText('Do not read this document for a test.')
    backend=FakeSpeech()
    r=ReadAloud(w,backend)
    r.test_button.click()
    assert backend.sent[0][1].startswith('Hello! I am Norbert')
    backend.event.emit('DONE',r.token,'')
    assert 'Voice test completed' in r.status.text()
    r.play()
    backend.failed.emit('Missing local voice.')
    assert 'Missing local voice.' in r.status.text() and not r.active
