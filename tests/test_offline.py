import os,sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop,QTimer
from author_alchemy.app import Studio
from author_alchemy import local_ai
import pytest
app=QApplication.instance() or QApplication([])

def test_offline_only(monkeypatch):
    monkeypatch.setenv('OLLAMA_HOST','https://example.invalid')
    env=local_ai.environment(9999)
    assert env.value('OLLAMA_HOST')=='127.0.0.1:9999'
    assert env.value('OLLAMA_NO_CLOUD')=='1'
    d=Studio()
    monkeypatch.setattr(local_ai,'executable',lambda:None)
    d.norbert.ai.setChecked(True)
    assert 'missing' in d.norbert.connection.text()
    assert d.norbert.runtime.port is None
    with pytest.raises(RuntimeError):d.norbert.runtime.request('chat')

@pytest.mark.skipif(os.name=='nt',reason='POSIX executable fixture')
def test_local_process(tmp_path,monkeypatch):
    path=tmp_path/'fake-ollama'
    path.write_text('#!'+sys.executable+'\n'+"""
from http.server import BaseHTTPRequestHandler,HTTPServer
import os,json
assert os.environ['OLLAMA_NO_CLOUD']=='1'
class Handler(BaseHTTPRequestHandler):
    def reply(self,value):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())
    def do_GET(self):
        assert self.path=='/api/tags'
        self.reply(dict(models=[dict(name=n,size=100,details=dict(format='gguf')) for n in ('test:latest','test:cloud','bad-cloud')]))
    def do_POST(self):
        assert self.path=='/api/chat'
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert body['model']=='test:latest'
        self.reply(dict(message=dict(content='Local answer')))
HTTPServer(('127.0.0.1',int(os.environ['OLLAMA_HOST'].split(':')[-1])),Handler).serve_forever()
""")
    path.chmod(0o700)
    monkeypatch.setattr(local_ai,'executable',lambda:str(path))
    window=Studio()
    dock=window.norbert
    def wait(predicate):
        loop=QEventLoop()
        poll=QTimer()
        poll.timeout.connect(lambda:loop.quit() if predicate() else None)
        poll.start(20)
        QTimer.singleShot(6000,loop,loop.quit)
        loop.exec()
        assert predicate()
    try:
        dock.ai.setChecked(True)
        wait(lambda:dock.selected_model is not None)
        assert dock.runtime.models==['test:latest']
        dock.entry.setText('Give me an idea')
        dock.submit()
        wait(lambda:dock.pending is None)
        assert 'Local answer' in dock.chat.toPlainText()
    finally:dock.runtime.stop()
