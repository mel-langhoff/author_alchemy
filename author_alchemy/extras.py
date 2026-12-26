from pathlib import Path
from uuid import uuid4
from datetime import datetime
from PySide6.QtCore import QTimer,QStandardPaths,Qt,QByteArray,QBuffer,QIODevice
from PySide6.QtWidgets import (QDialog,QLabel,QVBoxLayout,QHBoxLayout,QPushButton,
    QFileDialog,QCheckBox,QMessageBox,QInputDialog)
from PySide6.QtGui import QPixmap,QImageReader,QPainter
from .engine import save_project,load_project

def cover_pix(data,width,height):
    source=QPixmap()
    if not source.loadFromData(QByteArray.fromBase64(data['image'].encode())):
        raise ValueError('Unreadable cover')
    output=QPixmap(width,height)
    output.fill(Qt.white)
    scaled=source.scaled(width,height,Qt.KeepAspectRatioByExpanding if data.get('crop') else Qt.KeepAspectRatio,Qt.SmoothTransformation)
    painter=QPainter(output)
    painter.drawPixmap((width-scaled.width())//2,(height-scaled.height())//2,scaled)
    painter.end()
    return output

class Extras:
    def init_extras(self):
        self.folder=Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))/'AuthorAlchemy'/'Recovery'
        self.indicator=QLabel()
        self.statusBar().addPermanentWidget(self.indicator)
        self.reset_session()
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.snapshot)
        self.clock.start(30000)

    def reset_session(self,cover=None,history_id=None,unit="in"):
        if hasattr(self,'listener'):self.listener.reset()
        self.book={}
        if hasattr(self,'norbert'):self.norbert.sync()
        self.unit=unit
        self.recovered_from=None
        self.cover=cover
        self.extra_dirty=False
        self.version=0
        self.last=None
        import re
        key=history_id if isinstance(history_id,str) and re.fullmatch('[a-f0-9]{32}',history_id) else uuid4().hex
        self.draft=self.folder/(key+'.alchemy')
        prior=self.history()
        if prior: self.version=int(prior[-1].stem.split('-v')[-1])
        self.indicator.setText('Autosave on · 30 s')

    def payload(self):
        import copy
        return dict(self.settings,book=copy.deepcopy(self.book),cover=self.cover,unit=self.unit,history_id=self.draft.stem)

    def clear_draft(self):
        # Retain the three versions for manual recovery after a clean exit.
        try: self.draft.with_suffix('.pending').unlink(missing_ok=True)
        except OSError: pass
        self.last=None

    def history(self):
        return sorted(self.folder.glob(self.draft.stem+'-v*.alchemy'),key=lambda p:int(p.stem.split('-v')[-1]))

    def snapshot(self):
        if not self.editor.document().isModified() and not self.extra_dirty:
            if self.last is not None: self.clear_draft()
            return
        try:
            state=(self.editor.toHtml(),self.payload())
            if state==self.last: return
            self.folder.mkdir(parents=True,exist_ok=True)
            version=self.version+1
            target=self.folder/f'{self.draft.stem}-v{version}.alchemy'
            save_project(target,*state)
            self.version=version
            self.draft.with_suffix('.pending').write_text(self.windowTitle(),encoding='utf8')
            self.draft.with_suffix('.name').write_text(self.windowTitle(),encoding='utf8')
            for old in self.history()[:-3]:
                old.unlink(missing_ok=True)
            self.last=state
            self.indicator.setText(f'Autosaved v{version} · '+datetime.now().strftime('%H:%M:%S'))
        except Exception as e:
            self.indicator.setText('Autosave failed · use Ctrl+S')
            self.indicator.setToolTip(str(e))

    def recover(self,startup=False):
        from .tools import DEFAULT
        files=sorted(self.folder.glob('*.alchemy'),key=lambda p:p.stat().st_mtime,reverse=True)
        if startup:
            files=[p for p in files if (self.folder/(p.stem.split('-v')[0]+'.pending')).exists()]
        if not files:
            if not startup: QMessageBox.information(self,'Recovery','No saved drafts.')
            return
        def title(p):
            try: return (self.folder/(p.stem.split('-v')[0]+'.name')).read_text(encoding='utf8')
            except OSError: return 'Draft'
        labels=[title(p)+' · '+datetime.fromtimestamp(p.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')+' · '+p.stem[:8]+' · '+p.stem.split('-')[-1] for p in files]
        label,ok=QInputDialog.getItem(self,'Recover autosaved work','Open a draft as a new project',labels,0,False)
        if not ok: return
        try:
            path=files[labels.index(label)]
            data=load_project(path)
            if not self.safe_to_replace(): return
            self.editor.setHtml(data['html'])
            self.settings={k:data['settings'].get(k,v) for k,v in DEFAULT.items()}
            self.reset_session(data['settings'].get('cover'),unit=data['settings'].get('unit','in'))
            self.book=data["settings"].get("book",{})
            self.norbert.sync()
            self.path=None
            self.editor.document().setModified(True)
            self.setWindowTitle('Author Alchemy — Recovered draft')
            self.recovered_from=path
            self.extra_dirty=True
        except Exception as e: QMessageBox.warning(self,'Recovery failed',str(e))

    def cover_dialog(self):
        d=QDialog(self)
        d.setWindowTitle('Front cover preview')
        layout=QVBoxLayout(d)
        w,h=self.settings['width'],self.settings['height']
        scale=min(450/w,480/h)
        art=QLabel('Choose a front cover')
        art.setAlignment(Qt.AlignCenter)
        art.setFixedSize(round(w*scale),round(h*scale))
        art.setStyleSheet('background:#30291e;border:1px solid #bd9b59')
        layout.addWidget(art,0,Qt.AlignCenter)
        factor=2.54 if self.unit=='cm' else 1
        layout.addWidget(QLabel(f'{w*factor:g} × {h*factor:g} {self.unit} · Reading view only'))
        data=dict(self.cover or {})
        crop=QCheckBox('Fill trim and crop edges')
        crop.setChecked(bool(data.get('crop')))
        layout.addWidget(crop)
        def refresh():
            if data:
                data['crop']=crop.isChecked()
                art.setPixmap(cover_pix(data,art.width(),art.height()))
            else: art.setText('Choose a front cover')
        def pick():
            name,_=QFileDialog.getOpenFileName(d,'Choose cover','','Artwork (*.png *.jpg *.jpeg)')
            if not name: return
            reader=QImageReader(name)
            reader.setAutoTransform(True)
            image=reader.read()
            if image.isNull(): return QMessageBox.warning(d,'Cover',reader.errorString())
            if max(image.width(),image.height())>2000:
                image=image.scaled(2000,2000,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            buf=QBuffer()
            buf.open(QIODevice.WriteOnly)
            image.save(buf,'PNG')
            data['image']=bytes(buf.data().toBase64()).decode()
            refresh()
        row=QHBoxLayout()
        layout.addLayout(row)
        for title,fn in [('Choose image',pick),('Remove',lambda:(data.clear(),refresh())),('Apply',d.accept),('Cancel',d.reject)]:
            b=QPushButton(title)
            b.clicked.connect(fn)
            row.addWidget(b)
        crop.toggled.connect(refresh)
        refresh()
        if d.exec() and (data or None)!=self.cover:
            self.cover=data or None
            self.extra_dirty=True
            self.editor.document().setModified(True)
