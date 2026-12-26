import json,re
from . import gatekeeper
from .norbert_commands import route
from html import escape
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QActionGroup
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkRequest,QNetworkProxy
from PySide6.QtWidgets import (QDockWidget,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QTextEdit,
    QLineEdit,QPushButton,QComboBox,QCheckBox,QDialog,QFormLayout,QPlainTextEdit,QMessageBox)
from .raven import Raven
from .local_ai import LocalRuntime
from PySide6.QtWidgets import QFileDialog
from .familiar import TONES,GREETINGS,respond,messages

class NorbertDock(QDockWidget):
    def __init__(self,host):
        super().__init__('Ask Norbert',host)
        self.host=host
        self.setObjectName('norbertDock')
        self.setMinimumWidth(310)
        self.setMaximumWidth(510)
        self.net=QNetworkAccessManager(self)
        self.net.setProxy(QNetworkProxy(QNetworkProxy.NoProxy))
        self.pending=None
        self.rest=QTimer(self)
        self.rest.setSingleShot(True)
        self.rest.timeout.connect(lambda:self.mood('sleep' if self.bird.mood=='ready' else 'ready'))
        panel=QWidget()
        self.setWidget(panel)
        col=QVBoxLayout(panel)
        col.setSpacing(7)
        panel.setStyleSheet('''
            QWidget {background:#18141d;color:#efe4d2;font-size:13px}
            QLineEdit,QComboBox,QPushButton {padding:7px;background:#302638;border:1px solid #594861;border-radius:6px}
            QPushButton:hover {background:#534063}
            QPushButton#send {background:#ecc886;color:#271921;font-weight:bold}
            QTextEdit {border:0;background:#211b29;padding:6px;border-radius:8px}
            QLabel {color:#f5d794}
        ''')
        self.bird=Raven()
        col.addWidget(self.bird,0,Qt.AlignCenter)
        self.status=QLabel()
        self.status.setAlignment(Qt.AlignCenter)
        col.addWidget(self.status)
        self.tone=QComboBox()
        self.tone.addItems(TONES)
        self.tone.setToolTip('Norbert’s personality')
        memory=QPushButton('Memory')
        memory.clicked.connect(self.memory)
        motion=QCheckBox('Motion')
        motion.setChecked(True)
        motion.toggled.connect(self.animate)
        def row(*items):
            layout=QHBoxLayout()
            for w in items:layout.addWidget(w)
            col.addLayout(layout)
        row(self.tone,memory,motion)
        self.chat=QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setMinimumHeight(90)
        col.addWidget(self.chat,1)
        self.choice=QComboBox()
        self.run=QPushButton('Open')
        self.run.clicked.connect(self.execute)
        row(self.choice,self.run)
        self.ai=QCheckBox('Local chat')
        self.selected_model=None
        self.runtime=LocalRuntime(self,self.net)
        self.ai_menu=host.menuBar().addMenu('AI')
        self.connection=self.ai_menu.addAction('Local model offline')
        self.connection.setEnabled(False)
        self.ai_menu.addSeparator()
        self.model_menu=self.ai_menu.addMenu('Model')
        self.model_group=QActionGroup(self.model_menu)
        self.model_group.setExclusive(True)
        self.model_group.triggered.connect(self.choose_model)
        self.runtime.status.connect(self.connection.setText)
        self.runtime.found.connect(self.models_found)
        self.models_found([])
        refresh=self.ai_menu.addAction('Refresh local models')
        refresh.triggered.connect(lambda checked=False:self.runtime.start())
        importer=self.ai_menu.addAction('Import local GGUF…')
        importer.triggered.connect(lambda checked=False:self.import_model())
        self.ai.setToolTip('Local Ollama. Choose a model or refresh in the AI menu. Excerpts are opt-in.')
        self.attach=QCheckBox('Include selected text once')
        self.ai.toggled.connect(self.local_mode)
        col.addWidget(self.ai)
        col.addWidget(self.attach)
        self.plan=QCheckBox("Suggest tools only")
        self.plan.toggled.connect(self.attach.setDisabled)
        self.plan.toggled.connect(lambda *_:self.attach.setChecked(False))
        col.addWidget(self.plan)
        split=QPushButton("Separate dialogue…")
        split.clicked.connect(lambda:gatekeeper.review(host))
        listen=QPushButton("Read aloud…")
        listen.clicked.connect(lambda:host.listener.open_player())
        row(split,listen)
        self.entry=QLineEdit()
        self.entry.setPlaceholderText('Ask Norbert…')
        self.entry.setMaxLength(3000)
        self.send=QPushButton('Send')
        self.send.setObjectName('send')
        row(self.entry,self.send)
        self.send.clicked.connect(self.submit)
        self.entry.returnPressed.connect(self.submit)
        self.tone.currentTextChanged.connect(self.set_tone)
        self.actions={'read_aloud':('Read aloud',lambda:host.listener.open_player()),'split':('Separate dialogue',lambda:gatekeeper.review(host)),
            'spelling':('Spellcheck',lambda:host.review('Spelling')),
            'grammar':('Grammar check',lambda:host.review('Grammar checks')),
            'dialogue':('Dialogue quotes',lambda:host.review('Dialogue quotes')),
            'spacing':('Whitespace review',host.review),'layout':('Page layout',host.layout_options),
            'replace':('Find and replace',lambda:host.search(True)),'find':('Find',lambda:host.search(False)),
            'preview':('Print preview',host.preview),'reading':('Reading view',host.reading),
            'chapters':('Arrange chapters',host.arrange),'cover':('Cover preview',host.cover_dialog),
            'pdf':('Export PDF',host.export_pdf),'docx':('Export DOCX',host.export_docx),'epub':('Export EPUB',host.epub)}
        self.sync()

    def animate(self,on):
        self.bird.motion=on
        if on:self.bird.timer.start(50)
        else:self.bird.timer.stop()
        self.bird.update()

    def mood(self,key):
        self.rest.stop()
        self.bird.mood=key
        self.bird.update()
        self.status.setText({'ready':'Norbert  ·  Ready','happy':'Norbert  ·  At your service','thinking':'Norbert  ·  Thinking…','sleep':'Norbert  ·  Resting'}[key])
        if key=='happy':self.rest.start(2300)
        if key=='ready':self.rest.start(90000)

    def models_found(self,names):
        # Rebuild the menu after discovery, preserving a valid selection.
        previous=self.selected_model
        names=list(dict.fromkeys(names))
        for action in self.model_group.actions():
            self.model_group.removeAction(action)
        self.model_menu.clear()
        self.selected_model=previous if previous in names else (
            'qwen3:8b' if 'qwen3:8b' in names else names[0] if names else None)
        if not names:
            placeholder=self.model_menu.addAction('No local models · refresh AI menu')
            placeholder.setEnabled(False)
            return
        for name in names:
            # Escape ampersands so names do not become menu mnemonics.
            action=self.model_menu.addAction(name.replace('&','&&'))
            action.setData(name)
            action.setCheckable(True)
            self.model_group.addAction(action)
            action.setChecked(name==self.selected_model)

    def choose_model(self,action):
        name=action.data()
        if name in self.runtime.models:
            self.selected_model=name

    def import_model(self):
        if not self.runtime.port:
            self.runtime.start()
            return
        name,_=QFileDialog.getOpenFileName(self,'Local instruction model','','GGUF (*.gguf)')
        if name:self.runtime.import_file(name)

    def local_mode(self,on):
        if on:self.runtime.start()
        self.plan.setVisible(on)
        self.plan.setChecked(False)
        self.attach.setVisible(on)
        self.attach.setChecked(False)
        self.entry.setPlaceholderText('Ask your local model…' if on else 'Ask Norbert…')

    def sync(self):
        self.cancel()
        self.ai.setChecked(False)
        self.local_mode(False)
        self.entry.clear()
        self.chat.clear()
        self.options([])
        self.state=self.host.book.get('norbert',{'tone':'Cheeky','history':[],'notes':[]})
        self.tone.blockSignals(True)
        self.tone.setCurrentText(self.state['tone'])
        self.tone.blockSignals(False)
        self.line('assistant',GREETINGS[self.tone.currentText()])
        for role,value in self.state['history']:self.line(role,value)
        self.mood('ready')

    def persist(self):
        self.host.book['norbert']=self.state
        self.host.dirty()

    def set_tone(self,value):
        self.state['tone']=value
        self.persist()
        self.line('assistant',GREETINGS[value])
        self.mood('happy')

    def line(self,role,value):
        name,color=('You','#c9acdf') if role=='user' else ('Norbert','#efc577')
        self.chat.append(f'<p><b style="color:{color}">{name}</b><br>'+escape(value).replace('\n','<br>')+'</p>')
        self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())

    def memory(self):
        d=QDialog(self)
        d.setWindowTitle('Norbert · Book memory')
        form=QFormLayout(d)
        name=QLineEdit(self.state.get('name',''))
        name.setMaxLength(50)
        notes=QPlainTextEdit('\n'.join(self.state['notes']))
        form.addRow('Call me',name)
        form.addRow('Notes · one per line',notes)
        form.addRow(QLabel('Saved in this project and local draft copies.\nClearing here leaves older backups intact.'))
        clear=QCheckBox('Clear conversation and last tools')
        form.addRow(clear)
        ok=QPushButton('Save memory')
        ok.clicked.connect(d.accept)
        form.addRow(ok)
        if d.exec():
            lines=[s.strip() for s in notes.toPlainText().splitlines() if s.strip()]
            if len(lines)>30 or any(len(s)>500 for s in lines):
                return QMessageBox.warning(self,'Memory','Use up to 30 notes of 500 characters each.')
            self.state.update(name=name.text().strip(),notes=lines)
            if clear.isChecked():self.state.update(history=[],last=[])
            self.persist()
            self.sync()

    def options(self,keys):
        self.choice.clear()
        for k in keys:
            if k in self.actions:self.choice.addItem(self.actions[k][0],k)
        for w in (self.choice,self.run):w.setVisible(bool(self.choice.count()))

    def finish(self,prompt,answer,keys):
        self.options(keys)
        self.line('assistant',answer)
        self.state['history']=(self.state['history']+[('user',prompt),('assistant',answer)])[-40:]
        self.persist()
        self.mood('happy')

    def submit(self):
        if self.pending is not None:
            self.cancel()
            return
        q=self.entry.text().strip()
        if not q:return
        if 'read_aloud' in route(q) and not re.search(r"don.t|do not|never|without",q,re.I):
            self.entry.clear()
            self.line('user',q)
            return self.finish(q,'Ready to read. Open the player, choose a voice and press Play.',['read_aloud'])
        if not self.ai.isChecked() and re.search(r'dialogue|quotes?|speech',q,re.I) and re.search(r'line|paragraph|separat|split',q,re.I) and not re.search(r"don.t|do not|never|without",q,re.I):
            self.entry.clear()
            self.line('user',q)
            return self.finish(q,'Open the preview and check the paragraphs you want to split. I’ll keep your words intact.',['split'])
        if self.ai.isChecked():
            model=self.selected_model
            selected=self.host.editor.textCursor().selectedText().replace('\u2029','\n') if self.attach.isChecked() else ''
            if not model or model not in self.runtime.models:
                return self.line('assistant','Use AI → Refresh local models, or AI → Import local GGUF. No online fallback.')
            if self.attach.isChecked() and not 0<len(selected)<=4500:
                return self.line('assistant','Select 1 to 4,500 characters or uncheck the selection box.')
            self.attach.setChecked(False)
            self.options([])
            self.line('user',q)
            self.entry.clear()
            self.ask_local(q,model,selected)
            return
        self.entry.clear()
        self.line('user',q)
        answer,keys=respond(q,self.state,self.host.editor.toPlainText(),len(self.host.locations))
        self.finish(q,answer or 'Try “help” for offline commands. Switch on Local chat for open-ended questions.',keys)

    def ask_local(self,q,model,selection):
        try:req=self.runtime.request('chat')
        except RuntimeError:
            self.entry.setText(q)
            return self.line('assistant','Local Ollama stopped. Use AI → Refresh local models.')
        req.setHeader(QNetworkRequest.ContentTypeHeader,'application/json')
        data={'model':model,'stream':False,'messages':messages(self.state,q,selection),
              'options':{'num_ctx':4096,'num_predict':512,'temperature':0.45},'keep_alive':'60s'}
        planning=self.plan.isChecked()
        if planning:
            data.update(format=gatekeeper.SCHEMA,think=False,messages=[
                {'role':'system','content':'Choose up to four tools matching the request. split separates dialogue into paragraphs. dialogue changes quotation marks. read_aloud opens local text-to-speech for the manuscript. Use an empty list for unsupported, unclear or negative requests. No explanations.'},
                {'role':'user','content':q}])
            data['options'].update(num_predict=128,temperature=0)
        reply=self.net.post(req,json.dumps(data).encode())
        self.pending=reply
        self.send.setText('Stop')
        self.entry.setEnabled(False)
        self.mood('thinking')
        def done():
            reply.deleteLater()
            if self.pending is not reply:return
            self.pending=None
            self.entry.setEnabled(True)
            self.send.setText('Send')
            try:
                answer=json.loads(bytes(reply.readAll()))['message']['content'].strip()
                if not answer:raise ValueError()
            except (ValueError,KeyError,TypeError,AttributeError):
                self.mood('sleep')
                self.line('assistant','No reply. Check the AI menu for local model status, or turn off Local chat for built-in commands.')
                self.entry.setText(q)
                return
            if planning:
                try:keys=gatekeeper.validate(answer)
                except (ValueError,TypeError):
                    self.mood('ready')
                    return self.line('assistant','Invalid plan blocked. No tools opened.')
                return self.finish(q,'Review each suggested tool and open it individually.' if keys else 'No supported tools suggested.',keys)
            self.finish(q,answer,[])
        reply.finished.connect(done)

    def cancel(self):
        old=self.pending
        self.pending=None
        if old is not None:old.abort()
        self.send.setText('Send')
        self.entry.setEnabled(True)
        self.mood('ready')

    def execute(self):
        key=self.choice.currentData()
        if key in self.actions:
            self.mood('thinking')
            try:self.actions[key][1]()
            finally:self.mood('ready')
