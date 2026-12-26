"""Only local Python chooses the exact whitespace edits."""
import re,json
from dataclasses import dataclass
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QLabel,
    QListWidget,QListWidgetItem,QPushButton,QPlainTextEdit,QMessageBox,QSplitter)
from PySide6.QtGui import QTextCursor
from PySide6.QtCore import Qt
from .publishing import blocks

ALLOWED=('read_aloud','split','dialogue','grammar','spelling','spacing','layout','preview','find')
SCHEMA={'type':'object','properties':{'tools':{'type':'array','items':{'type':'string','enum':list(ALLOWED)},'maxItems':4}},'required':['tools'],'additionalProperties':False}

def validate(raw):
    if len(raw)>512:raise ValueError('Oversized response')
    data=json.loads(raw)
    if type(data)!=dict or set(data)!={'tools'}:raise ValueError('Unexpected fields')
    items=data['tools']
    if type(items)!=list or len(items)>4 or any(type(x)!=str or x not in ALLOWED for x in items) or len(set(items))!=len(items):
        raise ValueError('Invalid tool list')
    return items

@dataclass(frozen=True)
class Proposal:
    pos:int
    before:str
    cuts:tuple
    @property
    def after(self):
        out=self.before
        for a,b in reversed(self.cuts):out=out[:a]+'\n'+out[b:]
        return out

def propose(text,pos=0,isolate=False):
    # Reject nested, unbalanced, and mixed double quote pairs.
    pairs=[]
    start=None
    for m in re.finditer('["“”]',text):
        mark=m.group()
        if start is None:
            if mark=='”':return None
            start=m.start()
            close='”' if mark=='“' else '"'
        else:
            if mark!=close or not text[start+1:m.start()].strip():return None
            pairs.append((start,m.end()))
            start=None
    if start is not None or not pairs:return None
    cuts=set()
    for a,b in pairs:
        left=text[:a].rstrip(' \t')
        if left and len(left)<a:cuts.add((len(left),a))
        if isolate:
            end=len(text)-len(text[b:].lstrip(' \t'))
            if b<end<len(text):cuts.add((b,end))
    if not cuts:return None
    return Proposal(pos,text,tuple(sorted(cuts)))

def apply_approved(host,items,revision):
    doc=host.editor.document()
    if not items or doc.revision()!=revision:raise ValueError('Refresh the dialogue preview.')
    original=host.editor.toPlainText()
    offsets=[]
    for item in items:
        block=doc.findBlock(item.pos)
        if block.position()!=item.pos or block.text()!=item.before or item not in (propose(item.before,item.pos),propose(item.before,item.pos,True)):
            raise ValueError('Proposal no longer matches this manuscript.')
        for a,b in item.cuts:
            offsets.append(tuple(item.pos+len(item.before[:i].encode('utf-16-le'))//2 for i in (a,b)))
    if len(set(offsets))!=len(offsets):raise ValueError('Duplicate edit.')
    host.dirty()
    host.last=None
    previous=host.version
    host.snapshot()
    if host.version<=previous or host.last is None:raise RuntimeError('Backup failed. No edits applied.')
    cursor=QTextCursor(doc)
    count=0
    cursor.beginEditBlock()
    try:
        for a,b in sorted(offsets,reverse=True):
            cursor.setPosition(a)
            cursor.setPosition(b,QTextCursor.KeepAnchor)
            if not re.fullmatch('[ \t]+',cursor.selectedText()):raise ValueError('Unexpected text at split.')
            cursor.insertBlock()
            count+=1
        if original.split()!=host.editor.toPlainText().split():raise ValueError('Word check failed.')
    except Exception:
        cursor.endEditBlock()
        if count:doc.undo()
        raise
    cursor.endEditBlock()
    return count

def review(host):
    d=QDialog(host)
    d.setWindowTitle('Norbert · Separate dialogue')
    d.resize(850,570)
    col=QVBoxLayout(d)
    mode=QComboBox()
    mode.addItems(['Start each quote on a new line · keep following tags','Isolate quotes · split following tags too'])
    scope=QComboBox()
    scope.addItem('Entire manuscript')
    c=host.editor.textCursor()
    scope.addItem('Selected paragraphs')
    if c.hasSelection():scope.setCurrentIndex(1)
    for pos in host.locations:scope.addItem(host.editor.document().findBlock(pos).text())
    for widget in (scope,mode):col.addWidget(widget)
    info=QLabel()
    col.addWidget(info)
    rows=QListWidget()
    col.addWidget(rows)
    pair=QSplitter()
    previews=[]
    for title in ('Before','After'):
        panel=QPlainTextEdit()
        panel.setReadOnly(True)
        panel.setPlaceholderText(title)
        pair.addWidget(panel)
        previews.append(panel)
    col.addWidget(QLabel('Before                                          →                 After'))
    col.addWidget(pair)
    entries=[]
    doc=host.editor.document()
    rev=doc.revision()
    def display(i):
        for p in previews:p.clear()
        if 0<=i<len(entries):
            previews[0].setPlainText(entries[i].before)
            previews[1].setPlainText(entries[i].after)
    rows.currentRowChanged.connect(display)
    def scan():
        rows.clear()
        entries.clear()
        idx=scope.currentIndex()
        lo,hi=0,doc.characterCount()
        if idx==1:lo,hi=c.selectionStart(),c.selectionEnd()
        if idx>=2:lo,hi=(host.locations+[hi])[idx-2:idx]
        for b in blocks(doc):
            p=b.position()
            if hi<=lo or p>=hi or p+b.length()<=lo or b.textList() or QTextCursor(b).currentTable():continue
            proposal=propose(b.text(),p,mode.currentIndex()==1)
            if proposal:
                entries.append(proposal)
                row=QListWidgetItem(f'¶ {b.blockNumber()+1}    '+b.text()[:110],rows)
                row.setCheckState(Qt.Unchecked)
        info.setText(f'{len(entries)} candidate paragraphs. Review quoted titles and speech tags. Unbalanced quotes are skipped.')
        rows.setCurrentRow(0)
    mode.currentIndexChanged.connect(scan)
    scope.currentIndexChanged.connect(scan)
    scan()
    def choose():
        for i in range(rows.count()):rows.item(i).setCheckState(Qt.Checked)
    def commit():
        selected=[e for i,e in enumerate(entries) if rows.item(i).checkState()==Qt.Checked]
        if not selected:return QMessageBox.information(d,'Review','Check at least one paragraph first.')
        if QMessageBox.question(d,'Confirm edits',f'Back up and split {len(selected)} paragraphs?')!=QMessageBox.Yes:return
        try:n=apply_approved(host,selected,rev)
        except Exception as exc:return QMessageBox.warning(d,'Edit stopped',str(exc))
        host.statusBar().showMessage(f'{n} paragraph breaks added. Ctrl+Z undoes this batch.')
        d.accept()
    bar=QHBoxLayout()
    col.addLayout(bar)
    for title,fn in [('Select all',choose),('Cancel',d.reject),('Apply checked',commit)]:
        button=QPushButton(title)
        button.clicked.connect(fn)
        bar.addWidget(button)
    d.exec()
