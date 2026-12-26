"""Manage one private Ollama process. Never attach to a pre-existing server."""
import json,os,shutil,socket,re,tempfile
from pathlib import Path
from PySide6.QtCore import QObject,Signal,QProcess,QProcessEnvironment,QTimer,QUrl
from PySide6.QtNetwork import QNetworkRequest

ROOT=Path(__file__).resolve().parents[1]
def executable():
    name='ollama.exe' if os.name=='nt' else 'ollama'
    paths=[ROOT/'runtime'/name,Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'Programs'/'Ollama'/name]
    return next((str(x) for x in paths if x.is_file()),None) or shutil.which(name)

def environment(port):
    env=QProcessEnvironment.systemEnvironment()
    for key in env.keys():
        if key.lower().endswith('_proxy') or key.startswith('OLLAMA_') and key!='OLLAMA_MODELS':
            env.remove(key)
    for k,v in {'OLLAMA_HOST':f'127.0.0.1:{port}','OLLAMA_NO_CLOUD':'1','OLLAMA_KEEP_ALIVE':'60s','OLLAMA_NUM_PARALLEL':'1','NO_PROXY':'127.0.0.1'}.items():
        env.insert(k,v)
    return env

def installed(payload):
    result=[]
    for m in payload.get('models',[]):
        if not isinstance(m,dict):continue
        n=m.get('name','')
        if not isinstance(n,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?(?::[A-Za-z0-9_.-]+)?',n):continue
        if 'cloud' in n.lower() or m.get('remote_host') or m.get('remote_model'):continue
        if m.get('size',0)>0 and (m.get('details') or {}).get('format')=='gguf':result.append(n)
    return sorted(set(result))

class LocalRuntime(QObject):
    status=Signal(str)
    found=Signal(list)
    def __init__(self,parent,network):
        super().__init__(parent)
        self.network=network
        self.worker=QProcess(self)
        self.loader=QProcess(self)
        self.models=[]
        self.port=None
        self.stopping=False
        self.tmp=None
        self.worker.finished.connect(self.exited)
        self.worker.started.connect(self.refresh)
        self.worker.errorOccurred.connect(lambda *_:self.status.emit('Cannot start Ollama. Check runtime files.'))
        self.loader.finished.connect(self.imported)
        for process in (self.worker,self.loader):
            process.setStandardOutputFile(QProcess.nullDevice())
            process.setStandardErrorFile(QProcess.nullDevice())

    def start(self):
        if self.worker.state()!=QProcess.NotRunning:
            self.refresh()
            return
        binary=executable()
        if not binary:
            self.status.emit('Ollama missing · see OFFLINE.md')
            return
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            self.port=sock.getsockname()[1]
        self.stopping=False
        self.worker.setProcessEnvironment(environment(self.port))
        self.worker.start(binary,['serve'])
        self.status.emit('Starting local Ollama…')

    def request(self,endpoint):
        if self.worker.state()!=QProcess.Running or endpoint not in ('tags','chat'):
            raise RuntimeError('Local server unavailable')
        req=QNetworkRequest(QUrl(f'http://127.0.0.1:{self.port}/api/{endpoint}'))
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.ManualRedirectPolicy)
        req.setTransferTimeout(1500 if endpoint=='tags' else 120000)
        return req

    def refresh(self,attempt=0):
        if self.worker.state()!=QProcess.Running:return
        port=self.port
        reply=self.network.get(self.request('tags'))
        def complete():
            reply.deleteLater()
            if self.port!=port or self.worker.state()!=QProcess.Running:return
            try:
                if reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)!=200:raise ValueError()
                self.models=installed(json.loads(bytes(reply.readAll())))
            except (ValueError,TypeError,AttributeError):
                if attempt<15:QTimer.singleShot(400,self,lambda:self.refresh(attempt+1))
                else:self.status.emit('No local reply · try Refresh')
                return
            self.found.emit(self.models)
            self.status.emit('Local only · ready' if self.models else 'Choose a local GGUF to import')
        reply.finished.connect(complete)

    def import_file(self,path):
        if self.worker.state()!=QProcess.Running or self.loader.state()!=QProcess.NotRunning:return
        path=Path(path).resolve()
        try:
            with path.open('rb') as f:
                if f.read(4)!=b'GGUF':raise ValueError()
            if any(s in str(path) for s in ('"','\r','\n')):raise ValueError()
            self.tmp=tempfile.TemporaryDirectory()
            recipe=Path(self.tmp.name)/'Modelfile'
            recipe.write_text('FROM "'+path.as_posix()+'"\n',encoding='utf-8')
            import uuid
            self.loader.setProcessEnvironment(environment(self.port))
            self.loader.start(self.worker.program(),['create','norbert-'+uuid.uuid4().hex[:8],'-f',str(recipe)])
            self.status.emit('Importing local model…')
        except (OSError,ValueError):
            self.status.emit('Choose a readable GGUF file')

    def imported(self,code,*args):
        if self.tmp:self.tmp.cleanup()
        self.tmp=None
        if code:self.status.emit('Import failed · check format and disk space')
        else:self.refresh()

    def exited(self,*args):
        self.models=[]
        self.port=None
        self.found.emit([])
        if not self.stopping:self.status.emit('Server stopped · try Refresh')

    def stop(self):
        self.stopping=True
        for process in (self.loader,self.worker):
            if process.state()!=QProcess.NotRunning:
                process.kill()
                process.waitForFinished(2000)
