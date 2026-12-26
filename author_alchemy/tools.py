import re,json
from urllib.request import Request,build_opener,ProxyHandler
from PySide6.QtWidgets import *
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt
from .publishing import *

DEFAULT=dict(width=6,height=9,mirror=False,inside=.75,outside=.75,top=.75,bottom=.75,gutter=0.0,numbers=True,toc=True)

def suggestions(text,mode,find='',replace=''):
    if mode=='Spelling':
        from spellchecker import SpellChecker
        spell=SpellChecker()
        words=list(re.finditer(r"[A-Za-z]+(?:'[A-Za-z]+)?",text))
        unknown=spell.unknown(m.group() for m in words)
        return [(m.start(),m.end(),m.group()) for m in words if m.group().lower() in unknown]
    if mode=='Find and replace' and not find: return []
    rules={
        'Find and replace':[(re.escape(find),lambda m:replace)],
        'Dialogue quotes':[(r'(?<!\w)"(?=\S)',lambda m:'“'),(r'(?<=\S)"(?!\w)',lambda m:'”')],
        'Spacing':[(r'(?<=\S) {2,}(?=\S)',lambda m:' '),(r'[ \t]+$',lambda m:'')],
        'Ellipses':[(r'(?<!\.)\.{3}(?!\.)',lambda m:'…')],
        'Grammar checks':[(r'\b(\w+)[ \t]+\1\b',lambda m:m[1]),(r'\b(a) +([aeiou]\w*)',lambda m:m[1]+'n '+m[2])]}
    changes=[]
    for pattern,fn in rules[mode]:
        for m in re.finditer(pattern,text,re.M | (re.I if mode=='Grammar checks' else 0)):
            if all(m.start()>=b or m.end()<=a for a,b,_ in changes) if mode=='Grammar checks' else True:
                changes.append((m.start(),m.end(),fn(m)))
    return sorted(changes)

class Tools:
    def layout_options(self):
        d=QDialog(self)
        d.setWindowTitle('Book layout')
        form=QFormLayout(d)
        units=QComboBox()
        units.addItems(['Inches (in)','Centimeters (cm)'])
        units.setCurrentIndex(int(self.unit=='cm'))
        form.addRow('Units',units)
        values=self.settings.copy()
        controls={}
        for key,val in self.settings.items():
            if isinstance(val,bool):
                box=QCheckBox()
                box.setChecked(val)
            else:
                box=QDoubleSpinBox()
                box.setDecimals(4)
                box.valueChanged.connect(lambda v,k=key: values.update({k:v/(2.54 if units.currentIndex() else 1)}))
            controls[key]=box
            form.addRow({'toc':'Automatic contents','numbers':'Page numbers'}.get(key,key.title()),box)
        def convert():
            factor=2.54 if units.currentIndex() else 1
            for k,b in controls.items():
                if isinstance(b,QDoubleSpinBox):
                    b.blockSignals(True)
                    b.setRange(0 if k=='gutter' else .4*factor,24*factor)
                    b.setSingleStep(.1 if units.currentIndex() else .05)
                    b.setSuffix(' cm' if units.currentIndex() else ' in')
                    b.setValue(values[k]*factor)
                    b.blockSignals(False)
        units.currentIndexChanged.connect(convert)
        convert()
        form.labelForField(controls['mirror']).setText('Mirror on facing pages')
        def labels():
            mirrored=controls['mirror'].isChecked()
            for key,label in [('inside','Inside' if mirrored else 'Left'),('outside','Outside' if mirrored else 'Right')]:
                form.labelForField(controls[key]).setText(label)
        controls['mirror'].toggled.connect(labels)
        labels()
        form.addRow(QLabel('Gutter adds space on the left or mirrored inside edge.'))
        ok=QPushButton('Apply layout')
        ok.clicked.connect(d.accept)
        form.addRow(ok)
        if d.exec():
            s={k:b.isChecked() if isinstance(b,QCheckBox) else values[k] for k,b in controls.items()}
            if s['width']-s['inside']-s['outside']-s['gutter']<2 or s['height']-s['top']-s['bottom']<2:
                return QMessageBox.warning(self,'Layout','Leave at least 2 in (5.08 cm) of usable width and height.')
            self.extra_dirty=True
            self.unit='cm' if units.currentIndex() else 'in'
            self.settings=s
            self.editor.document().setModified(True)

    def reading(self):
        self.preview(True)

    def preview(self,reading=False):
        from PySide6.QtGui import QShortcut,QKeySequence
        pdf=fitz.open(stream=pdf_bytes(self.editor.document(),self.settings | self.book),filetype='pdf')
        d=QDialog(self)
        d.setWindowTitle('Reading view' if reading else 'Print proof')
        d.resize(1060,780)
        col=QVBoxLayout(d)
        bar=QHBoxLayout()
        col.addLayout(bar)
        if self.book.get('guides') and not reading:
            for pg in pdf:
                s=self.settings
                l,r=s['inside']+s['gutter'],s['outside']
                if pg.number%2 and s['mirror']:l,r=r,l
                pg.draw_rect(fitz.Rect(l*72,s['top']*72,pg.rect.width-r*72,pg.rect.height-s['bottom']*72),color=(.1,.5,.7),width=.5)
                pg.draw_rect(pg.rect+(.5,.5,-.5,-.5),color=(.9,.3,.2),width=.7)
        num=QSpinBox()
        has_cover=bool(reading and self.cover)
        num.setRange(0 if has_cover else 1,len(pdf))
        if has_cover: num.setSpecialValueText("Cover")
        facing=QCheckBox('Facing pages')
        zoom=QSpinBox()
        zoom.setRange(25,200)
        zoom.setValue(100)
        zoom.setSuffix('%')
        for w in [QLabel('Page'),num,QLabel(f'of {len(pdf)}'),facing,zoom]: bar.addWidget(w)
        def move(step):
            start=num.value()
            if has_cover and (start==0 or (start==1 and step<0)):
                num.setValue(1 if step>0 else 0)
                return
            if facing.isChecked():
                start=start//2*2
                if step>0 and start+2>len(pdf): return
                step*=2
            num.setValue(max(1,min(len(pdf),start+step)))
        for title,key,step in [('Previous','Left',-1),('Next','Right',1)]:
            button=QPushButton(title)
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False,delta=step:move(delta))
            bar.addWidget(button)
            QShortcut(QKeySequence(key),d,activated=lambda delta=step:move(delta))
        close=QPushButton('Back to editor')
        close.clicked.connect(d.accept)
        bar.addWidget(close)
        QShortcut(QKeySequence('F11'),d,activated=d.accept)
        scroll=QScrollArea()
        scroll.setFocusPolicy(Qt.NoFocus)
        scroll.setAlignment(Qt.AlignCenter)
        col.addWidget(scroll)
        def render():
            paper=QWidget()
            row=QHBoxLayout(paper)
            n=num.value()
            if n==0:
                from .extras import cover_pix
                rect=pdf[0].rect
                screen=d.screen().geometry()
                z=min((screen.width()-90)/rect.width,(screen.height()-120)/rect.height)*zoom.value()/100
                label=QLabel()
                label.setPixmap(cover_pix(self.cover,round(rect.width*z),round(rect.height*z)))
                row.addWidget(label)
                paper.adjustSize()
                scroll.setWidget(paper)
                return
            pages=[n] if not facing.isChecked() else [n//2*2,n//2*2+1]
            for i in pages:
                label=QLabel()
                if 1<=i<=len(pdf):
                    z=zoom.value()/100
                    if reading:
                        rect=pdf[0].rect
                        screen=d.screen().geometry()
                        z*=min((screen.width()-90)/(len(pages)*rect.width),(screen.height()-120)/rect.height)
                    pix=pdf[i-1].get_pixmap(matrix=fitz.Matrix(z,z))
                    image=QPixmap()
                    image.loadFromData(pix.tobytes())
                    label.setPixmap(image)
                else: label.setFixedWidth(int(pdf[0].rect.width*zoom.value()/100))
                row.addWidget(label)
            paper.adjustSize()
            scroll.setWidget(paper)
        num.valueChanged.connect(render)
        facing.toggled.connect(render)
        zoom.valueChanged.connect(render)
        if reading:
            d.setWindowState(Qt.WindowFullScreen)
            close.setFocus()
        render()
        d.exec()
        pdf.close()

    def review(self,mode='Spacing'):
        text=self.editor.toPlainText()
        d=QDialog(self)
        d.resize(880,550)
        d.setWindowTitle('The Crucible · review changes')
        col=QVBoxLayout(d)
        select=QComboBox()
        select.addItems(['Spacing','Dialogue quotes','Ellipses','Find and replace','Spelling','Grammar checks'])
        select.setCurrentText(mode)
        col.addWidget(select)
        scope=QComboBox()
        scope.addItem('Entire manuscript')
        positions=[]
        for p in self.locations:
            scope.addItem(self.editor.document().findBlock(p).text())
            cursor=self.editor.textCursor()
            cursor.setPosition(0)
            cursor.setPosition(p,QTextCursor.KeepAnchor)
            positions.append(len(cursor.selectedText()))
        positions.append(len(text))
        col.addWidget(scope)
        find=QLineEdit()
        find.setPlaceholderText('Find exact text')
        replace=QLineEdit()
        replace.setPlaceholderText('Replacement')
        col.addWidget(find)
        col.addWidget(replace)
        table=QTableWidget(0,3)
        table.setHorizontalHeaderLabels(['Use','Context','Replacement · editable'])
        table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        table.setColumnWidth(0,60)
        table.setColumnWidth(2,190)
        scan=QPushButton('Scan manuscript')
        col.addWidget(scan)
        col.addWidget(table)
        changes=[]
        def reset():
            changes.clear()
            table.setRowCount(0)
            find.setVisible(select.currentIndex()==3)
            replace.setVisible(select.currentIndex()==3)
        def run():
            reset()
            changes.extend(suggestions(text,select.currentText(),find.text(),replace.text()))
            if scope.currentIndex():
                j=scope.currentIndex()-1
                changes[:]=[e for e in changes if positions[j]<=e[0] and e[1]<=positions[j+1]]
            if select.currentText()=='Spelling':
                changes[:]=[e for e in changes if e[2].lower() not in self.book.get('dictionary',[])]
                from spellchecker import SpellChecker
                dictionary=SpellChecker(distance=1)
                fixes={word:dictionary.correction(word.lower()) or word for word in {c[2] for c in changes}}
                changes[:]=[(a,b,fixes[word].capitalize() if word.istitle() else fixes[word]) for a,b,word in changes]
            table.setRowCount(len(changes))
            for i,(a,b,new) in enumerate(changes):
                item=QTableWidgetItem()
                item.setFlags(Qt.ItemIsEnabled|Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
                table.setItem(i,0,item)
                context=QTableWidgetItem(text[max(0,a-25):a]+'【'+text[a:b]+'】'+text[b:b+25])
                context.setFlags(Qt.ItemIsEnabled)
                table.setItem(i,1,context)
                table.setItem(i,2,QTableWidgetItem(new))
            scan.setText(f'Scan manuscript · {len(changes)} matches')
        def check():
            for i in range(len(changes)): table.item(i,0).setCheckState(Qt.Checked)
        for title,fn in [('Select all',check),('Apply checked changes',d.accept)]:
            btn=QPushButton(title)
            btn.clicked.connect(fn)
            col.addWidget(btn)
        recipes=QComboBox()
        recipes.addItems(list(self.book.get('recipes',{})))
        col.addWidget(recipes)
        def save_recipe():
            name,ok=QInputDialog.getText(d,'Save recipe','Name')
            if ok and name:
                self.book.setdefault('recipes',{})[name]=[select.currentText(),find.text(),replace.text()]
                if recipes.findText(name)<0: recipes.addItem(name)
                recipes.setCurrentText(name)
                self.dirty()
        def load_recipe():
            if recipes.currentText():
                operation,old,new=self.book['recipes'][recipes.currentText()]
                select.setCurrentText(operation)
                find.setText(old)
                replace.setText(new)
                run()
        for title,fn in [('Save rule as recipe',save_recipe),('Load recipe',load_recipe)]:
            button=QPushButton(title)
            button.clicked.connect(fn)
            col.addWidget(button)
        scope.currentIndexChanged.connect(reset)
        select.currentIndexChanged.connect(reset)
        find.textChanged.connect(reset)
        replace.textChanged.connect(reset)
        scan.clicked.connect(run)
        run()
        if d.exec():
            edits=[(a,b,table.item(i,2).text()) for i,(a,b,_) in enumerate(changes)
                   if table.item(i,0).checkState()==Qt.Checked and table.item(i,2).text()!=text[a:b]]
            if edits: apply_changes(self.editor,edits)

    def search(self,replace_mode):
        d=QDialog(self)
        d.setWindowTitle('Find and replace' if replace_mode else 'Find')
        d.resize(560,380)
        col=QVBoxLayout(d)
        query=QLineEdit()
        query.setPlaceholderText('Find text')
        query.setText(self.editor.textCursor().selectedText())
        query.selectAll()
        col.addWidget(query)
        replacement=QLineEdit()
        if replace_mode:
            replacement.setPlaceholderText('Replace with · blank deletes matches')
            col.addWidget(replacement)
        case=QCheckBox('Match case')
        whole=QCheckBox('Whole words')
        bar=QHBoxLayout()
        col.addLayout(bar)
        bar.addWidget(case)
        bar.addWidget(whole)
        status=QLabel()
        col.addWidget(status)
        results=QListWidget()
        col.addWidget(results)
        hits=[]
        def scan():
            results.clear()
            hits.clear()
            text=self.editor.toPlainText()
            if query.text():
                pattern=re.escape(query.text())
                if whole.isChecked(): pattern=r'(?<!\w)'+pattern+r'(?!\w)'
                hits.extend(re.finditer(pattern,text,0 if case.isChecked() else re.I))
            status.setText(f'{len(hits)} matches')
        def jump(i):
            if not 0<=i<len(hits): return
            m=hits[i]
            c=self.editor.textCursor()
            c.setPosition(len(m.string[:m.start()].encode('utf-16-le'))//2)
            c.setPosition(c.position()+len(m.group().encode('utf-16-le'))//2,QTextCursor.KeepAnchor)
            self.editor.setTextCursor(c)
            self.editor.ensureCursorVisible()
            status.setText(f'{i+1} of {len(hits)}')
        def show_all():
            scan()
            for m in hits:
                results.addItem(m.string[max(0,m.start()-32):m.start()]+'【'+m.group()+'】'+m.string[m.end():m.end()+32])
        def step(delta):
            if hits:
                i=results.currentRow()
                if not results.count(): show_all()
                results.setCurrentRow((i+delta)%len(hits) if i>=0 else (0 if delta>0 else len(hits)-1))
        def change(all_matches):
            if not hits: return
            i=max(0,results.currentRow())
            if all_matches and QMessageBox.question(d,'Replace all',f'Replace all {len(hits)} matches?')!=QMessageBox.Yes: return
            selected=hits if all_matches else [hits[i]]
            pos=hits[i].start()+len(replacement.text())
            apply_changes(self.editor,[(m.start(),m.end(),replacement.text()) for m in selected])
            show_all()
            if hits and not all_matches:
                results.setCurrentRow(next((j for j,m in enumerate(hits) if m.start()>=pos),0))
        actions=[('Previous',lambda:step(-1)),('Next',lambda:step(1)),('Find all',show_all)]
        if replace_mode: actions.extend([('Replace',lambda:change(False)),('Replace all',lambda:change(True))])
        row=QHBoxLayout()
        col.addLayout(row)
        for name,fn in actions:
            btn=QPushButton(name)
            btn.setAutoDefault(False)
            btn.clicked.connect(fn)
            row.addWidget(btn)
        query.returnPressed.connect(lambda:step(1))
        query.textChanged.connect(scan)
        case.toggled.connect(scan)
        whole.toggled.connect(scan)
        results.currentRowChanged.connect(jump)
        scan()
        query.setFocus()
        d.exec()
        self.editor.setFocus()
