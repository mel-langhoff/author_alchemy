import re, difflib, base64
from html import escape
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import Qt,QTimer
from .publishing import blocks,heading,apply_changes

class Proof(QSyntaxHighlighter):
    def __init__(self,host):
        from spellchecker import SpellChecker
        self.host=host
        self.spell=SpellChecker(distance=1)
        super().__init__(host.editor.document())

    def highlightBlock(self,text):
        if not self.host.live: return
        for pattern,color in [(r"[A-Za-z]+(?:'[A-Za-z]+)?",'#ae2020'),(r'\b(\w+) +\1\b|\ba +[aeiou]\w*','#245bc0')]:
            for m in re.finditer(pattern,text,re.I):
                if color=='#ae2020' and (m.group().lower() in self.host.book.get('dictionary',[]) or not self.spell.unknown([m.group()])): continue
                f=QTextCharFormat()
                f.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
                f.setUnderlineColor(QColor(color))
                self.setFormat(len(text[:m.start()].encode('utf-16-le'))//2,len(m.group().encode('utf-16-le'))//2,f)

class Workshop:
    def setup_workshop(self,file,view,side):
        self.live=False
        self.proof=Proof(self)
        self.editor.setContextMenuPolicy(Qt.CustomContextMenu)
        self.editor.customContextMenuRequested.connect(self.word_menu)
        self.action(view,'Toggle live proofreading',self.toggle_live)
        self.action(view,'Toggle formatting marks',self.marks)
        self.action(view,'Toggle chapter panel',lambda:side.parentWidget().setHidden(not side.parentWidget().isHidden()))
        self.action(file,'Export EPUB',self.epub)
        self.action(file,'Replace in original DOCX copy',self.original_copy)
        fmt=self.menuBar().addMenu('Format')
        ins=self.menuBar().addMenu('Insert')
        manage=self.menuBar().addMenu('Manuscript')
        pub=self.menuBar().addMenu('Publish')
        self.action(pub,'Drag margin rulers',self.ruler_dialog)
        for name,fn in [('Paragraph spacing and indent',self.paragraph),('Bullets',lambda:self.editor.textCursor().createList(QTextListFormat.ListDisc)),('Numbered list',lambda:self.editor.textCursor().createList(QTextListFormat.ListDecimal)),('Text color',lambda:self.color(False)),('Highlight',lambda:self.color(True)),('Copy format',self.copy_format),('Apply copied format',self.paint_format),('Indent dialogue paragraphs',self.dialogue),('Remove manual page breaks',self.remove_breaks)]:
            self.action(fmt,name,fn)
        for name,fn in [('Image',self.image),('Table',self.table),('Hyperlink',self.link),('Page break',self.page_break),('Scene divider',lambda:self.editor.insertPlainText('\n⁂\n')),('Endnote',self.endnote)]:
            self.action(ins,name,fn)
        for name,fn in [('Arrange chapters',self.arrange),('Renumber chapters',self.renumber),('Bookmark selection',self.bookmark),('Go to bookmark',self.goto_bookmark),('Start revision',self.track),('Review revision',self.compare),('Comment on selection',self.comment)]:
            self.action(manage,name,fn)
        for key in ['Comments','Project notes','Characters','Locations','Scenes','Timeline']:
            self.action(manage,key,lambda k=key:self.notes(k))
        self.action(pub,'Book settings',self.book_settings)
        self.action(pub,'Insert front matter',self.front)
        self.action(pub,'Cover spread',self.spread)
        self.action(pub,'Print proof',self.preview)

    def dirty(self):
        self.extra_dirty=True
        self.editor.document().setModified(True)

    def toggle_live(self):
        self.live=not self.live
        self.proof.rehighlight()
        self.statusBar().showMessage('Live checks on' if self.live else 'Live checks off')

    def word_menu(self,pos):
        c=self.editor.cursorForPosition(pos)
        c.select(QTextCursor.WordUnderCursor)
        word=c.selectedText()
        menu=self.editor.createStandardContextMenu()
        if word.isalpha():
            menu.addSeparator()
            for option in sorted(self.proof.spell.candidates(word) or [])[:6]:
                if option.lower()!=word.lower():
                    menu.addAction(option,lambda checked=False,v=option:c.insertText(v))
            def add():
                self.book.setdefault('dictionary',[]).append(word.lower())
                self.dirty()
                self.proof.rehighlight()
            menu.addAction('Add to project dictionary',add)
        menu.exec(self.editor.viewport().mapToGlobal(pos))

    def marks(self):
        doc=self.editor.document()
        opt=doc.defaultTextOption()
        opt.setFlags(opt.flags() ^ (QTextOption.ShowTabsAndSpaces|QTextOption.ShowLineAndParagraphSeparators))
        doc.setDefaultTextOption(opt)
        doc.markContentsDirty(0,doc.characterCount())

    def paragraph(self):
        val,ok=QInputDialog.getDouble(self,'Paragraph','First line indent in points',18,0,144)
        if not ok: return
        line,ok=QInputDialog.getInt(self,'Paragraph','Line spacing (%)',120,80,300)
        if ok:
            f=QTextBlockFormat()
            f.setTextIndent(val*96/72)
            f.setLineHeight(line,QTextBlockFormat.ProportionalHeight.value)
            self.editor.textCursor().mergeBlockFormat(f)

    def color(self,bg):
        color=QColorDialog.getColor(parent=self)
        if color.isValid():
            (self.editor.setTextBackgroundColor if bg else self.editor.setTextColor)(color)

    def copy_format(self):
        self.brush=self.editor.textCursor().charFormat()

    def paint_format(self):
        if hasattr(self,'brush'): self.editor.textCursor().mergeCharFormat(self.brush)

    def image(self):
        p,_=QFileDialog.getOpenFileName(self,'Illustration','','Images (*.png *.jpg *.jpeg)')
        if not p: return
        pix=QImage(p)
        if pix.isNull(): return
        f=QTextImageFormat()
        mime='png' if p.lower().endswith('.png') else 'jpeg'
        f.setName('data:image/'+mime+';base64,'+base64.b64encode(Path(p).read_bytes()).decode())
        w=min(pix.width(),(self.settings['width']-self.settings['inside']-self.settings['outside']-self.settings['gutter'])*92)
        f.setWidth(w)
        f.setHeight(w*pix.height()/pix.width())
        self.editor.textCursor().insertImage(f)

    def table(self):
        r,ok=QInputDialog.getInt(self,'Table','Rows',3,1,100)
        if not ok:return
        n,ok=QInputDialog.getInt(self,'Table','Columns',2,1,20)
        if ok:self.editor.textCursor().insertTable(r,n)

    def link(self):
        url,ok=QInputDialog.getText(self,'Link','Web address',text='https://')
        if ok and url.startswith(('https://','http://')):
            c=self.editor.textCursor()
            label=c.selectedText() or url
            c.insertHtml(f'<a href="{escape(url)}">{escape(label)}</a>')

    def page_break(self):
        c=self.editor.textCursor()
        c.insertBlock()
        fmt=c.blockFormat()
        fmt.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
        c.setBlockFormat(fmt)
        self.editor.setTextCursor(c)

    def block_edit(self,remove=False):
        c=self.editor.textCursor()
        targets=[b for b in blocks(self.editor.document()) if (not c.hasSelection() or c.selectionStart()<=b.position()+b.length()-1 and b.position()<c.selectionEnd()) and
                 (bool(b.blockFormat().pageBreakPolicy().value) if remove else b.text().lstrip().startswith(('"','“','‘','—')))]
        if QMessageBox.question(self,'Review paragraphs',f'{"Clear breaks in" if remove else "Indent"} {len(targets)} paragraphs?\n'+'\n'.join(b.text()[:65] for b in targets[:6]))!=QMessageBox.Yes:return
        c.beginEditBlock()
        for b in targets:
            f=b.blockFormat()
            if remove:f.setPageBreakPolicy(QTextFormat.PageBreak_Auto)
            else:f.setTextIndent(24)
            QTextCursor(b).setBlockFormat(f)
        c.endEditBlock()

    def dialogue(self):self.block_edit()
    def remove_breaks(self):self.block_edit(True)

    def endnote(self):
        note,ok=QInputDialog.getMultiLineText(self,'Endnote','Note')
        if ok and note:
            c=self.editor.textCursor()
            c.beginEditBlock()
            number=len(re.findall(r"(?m)^\[\d+\] ",self.editor.toPlainText()))+1
            tag=f"[{number}]"
            c.insertText(tag)
            end=QTextCursor(c)
            end.movePosition(QTextCursor.End)
            end.insertText('\n'+tag+' '+note)
            c.endEditBlock()

    def arrange(self):
        d=QDialog(self)
        d.setWindowTitle('Drag chapters into order')
        col=QVBoxLayout(d)
        lst=QListWidget()
        lst.setDragDropMode(QAbstractItemView.InternalMove)
        col.addWidget(lst)
        for i,p in enumerate(self.locations):
            item=QListWidgetItem(self.editor.document().findBlock(p).text(),lst)
            item.setData(Qt.UserRole,i)
        btn=QPushButton('Apply order')
        btn.clicked.connect(d.accept)
        col.addWidget(btn)
        if d.exec() and lst.count():self.reorder([lst.item(i).data(Qt.UserRole) for i in range(lst.count())])

    def reorder(self,order):
        doc=self.editor.document()
        starts=self.locations[:]+[doc.characterCount()]
        parts=[]
        for a,b in zip(starts,starts[1:]):
            c=QTextCursor(doc)
            c.setPosition(a)
            c.setPosition(b-1,QTextCursor.KeepAnchor)
            parts.append((c.selection(),doc.findBlock(a).blockFormat()))
        c=QTextCursor(doc)
        c.beginEditBlock()
        c.setPosition(starts[0])
        c.movePosition(QTextCursor.End,QTextCursor.KeepAnchor)
        c.removeSelectedText()
        for j,i in enumerate(order):
            if j:c.insertBlock()
            c.setBlockFormat(parts[i][1])
            c.insertFragment(parts[i][0])
        c.endEditBlock()

    def renumber(self):
        edits=[]
        n=0
        offset=0
        for line in self.editor.toPlainText().split('\n'):
            m=heading.match(line)
            if m:
                n+=1
                edits.append((offset,offset+m.end(),f'Chapter {n}'))
            offset+=len(line)+1
        if QMessageBox.question(self,'Chapters',f'Renumber {n} headings in reading order?')==QMessageBox.Yes:apply_changes(self.editor,edits)

    def bookmark(self):
        c=self.editor.textCursor()
        label=c.selectedText() or c.block().text()[:70]
        if label:
            self.book.setdefault('marks',[]).append([label,c.selectionStart()])
            self.dirty()

    def goto_bookmark(self):
        marks=self.book.get('marks',[])
        if not marks:return QMessageBox.information(self,'Bookmarks','Select text and choose Bookmark selection first.')
        names=[f'{i+1} · {m[0]}' for i,m in enumerate(marks)]
        name,ok=QInputDialog.getItem(self,'Bookmarks','Go to',names,0,False)
        if ok:
            text,pos=marks[names.index(name)]
            doc=self.editor.document()
            c=doc.find(text,max(0,pos-30))
            if c.isNull():c=doc.find(text)
            if c.isNull():return QMessageBox.warning(self,'Bookmark','The marked text has changed.')
            self.editor.setTextCursor(c)

    def notes(self,key):
        value,ok=QInputDialog.getMultiLineText(self,key,'Private project notes',self.book.get(key,''))
        if ok:
            self.book[key]=value
            self.dirty()

    def comment(self):
        c=self.editor.textCursor()
        note,ok=QInputDialog.getText(self,'Comment','Comment on selected passage')
        if ok:
            self.book['Comments']=self.book.get('Comments','')+'\n“'+c.selectedText()+'” — '+note+'\n'
            self.dirty()

    def track(self):
        if 'revision' in self.book:return self.compare()
        self.book['revision']=self.editor.toHtml()
        self.dirty()
        self.statusBar().showMessage('Revision started · use Review revision to accept or reject')

    def compare(self):
        if 'revision' not in self.book:return QMessageBox.information(self,'Revision','Choose Start revision before editing.')
        old=QTextDocument()
        old.setHtml(self.book['revision'])
        d=QDialog(self)
        d.resize(760,520)
        col=QVBoxLayout(d)
        text=QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText('\n'.join(difflib.unified_diff(old.toPlainText().splitlines(),self.editor.toPlainText().splitlines(),lineterm='')) or 'No text differences. Formatting changes are not shown.')
        col.addWidget(text)
        for label,result in [('Accept entire revision',1),('Restore original content and formatting',2),('Keep reviewing',0)]:
            b=QPushButton(label)
            b.clicked.connect(lambda checked=False,v=result:d.done(v))
            col.addWidget(b)
        value=d.exec()
        if value==2:self.editor.setHtml(self.book['revision'])
        if value:
            del self.book['revision']
            self.dirty()

    def book_settings(self):
        d=QDialog(self)
        d.setWindowTitle('Publication settings')
        form=QFormLayout(d)
        template=QComboBox()
        template.addItems(['Keep current trim','Paperback · 5 × 8 in','Trade paperback · 6 × 9 in','Hardcover · 6.14 × 9.21 in'])
        form.addRow('Trim preset',template)
        fields={}
        for key,title in [('title','Book title'),('author','Author'),('odd','Right header'),('even','Left header'),('footer','Footer'),('spine','Spine text')]:
            fields[key]=QLineEdit(self.book.get(key,''))
            form.addRow(title,fields[key])
        checks={}
        for key,label in [('recto','Open chapters on right pages (PDF)'),('roman','Roman contents numbering (PDF)'),('guides','Show safe area and trim guides in preview')]:
            checks[key]=QCheckBox(label)
            checks[key].setChecked(self.book.get(key,False))
            form.addRow(checks[key])
        btn=QPushButton('Apply')
        btn.clicked.connect(d.accept)
        form.addRow(btn)
        if d.exec():
            if template.currentIndex():
                w,h=[None,(5,8),(6,9),(6.14,9.21)][template.currentIndex()]
                if w-self.settings['inside']-self.settings['outside']-self.settings['gutter']<2 or h-self.settings['top']-self.settings['bottom']<2:
                    return QMessageBox.warning(self,'Trim','Reduce margins before applying this preset.')
                self.settings.update(width=w,height=h)
            self.book.update({k:v.text() for k,v in fields.items()})
            self.book.update({k:v.isChecked() for k,v in checks.items()})
            self.dirty()

    def front(self):
        d=QDialog(self)
        form=QFormLayout(d)
        fields=[]
        for label,val in [('Title',self.book.get('title','')),('Author',self.book.get('author','')),('Copyright',''),('Dedication',''),('Acknowledgments','')]:
            widget=QLineEdit(val)
            fields.append(widget)
            form.addRow(label,widget)
        btn=QPushButton('Insert at manuscript start')
        btn.clicked.connect(d.accept)
        form.addRow(btn)
        if d.exec():
            title,author,copyright,dedication,thanks=[escape(v.text()) for v in fields]
            html=''.join('<div align="center">'+t+'</div><p style="page-break-before:always"></p>' for t in [f'<h1>{title}</h1><p>{author}</p>' if title or author else '', copyright,dedication,'<h2>Acknowledgments</h2>'+thanks if thanks else ''] if t)
            QTextCursor(self.editor.document()).insertHtml(html)

    def spread(self):
        from .extras import cover_pix
        d=QDialog(self)
        d.setWindowTitle('Cover concept · illustrative spine width')
        col=QVBoxLayout(d)
        row=QHBoxLayout()
        col.addLayout(row)
        back=self.book.get('back')
        w=min(360,round(420*self.settings['width']/self.settings['height']))
        h=round(w*self.settings['height']/self.settings['width'])
        def panel(data,label):
            box=QLabel(label)
            box.setAlignment(Qt.AlignCenter)
            box.setFixedSize(w,h)
            box.setStyleSheet('border:1px solid #b59653')
            if data:box.setPixmap(cover_pix(data,w,h))
            row.addWidget(box)
            return box
        left=panel(back,'Back cover')
        spine=QLabel()
        pix=QPixmap(38,h)
        pix.fill(QColor('#443622'))
        painter=QPainter(pix)
        painter.setPen(QColor('#ffe0a0'))
        painter.rotate(90)
        painter.drawText(0,-38,h,38,Qt.AlignCenter,self.book.get('spine') or self.book.get('title',''))
        painter.end()
        spine.setPixmap(pix)
        row.addWidget(spine)
        panel(self.cover,'Choose front artwork via Cover')
        def pick():
            name,_=QFileDialog.getOpenFileName(d,'Back artwork','','Images (*.png *.jpg *.jpeg)')
            if name and not QImage(name).isNull():
                data={'image':base64.b64encode(Path(name).read_bytes()).decode()}
                left.setPixmap(cover_pix(data,w,h))
                self.book['back']=data
                self.dirty()
        button=QPushButton('Choose back artwork')
        button.clicked.connect(pick)
        col.addWidget(button)
        d.exec()

    def epub(self):
        from .digital import epub_bytes
        path,_=QFileDialog.getSaveFileName(self,'Export ebook','','EPUB (*.epub)')
        if path:
            try:
                data=epub_bytes(self.editor.document(),self.book)
                with open(path if path.lower().endswith('.epub') else path+'.epub','xb') as f:f.write(data)
                self.statusBar().showMessage('EPUB exported')
            except Exception as exc:QMessageBox.warning(self,'EPUB export failed',str(exc))

    def original_copy(self):
        from .original import patch_word
        src,_=QFileDialog.getOpenFileName(self,'Choose original Word file','','Word (*.docx)')
        if not src:return
        old,ok=QInputDialog.getText(self,'Word copy','Exact text within a single Word text run')
        if not ok or not old:return
        new,ok=QInputDialog.getText(self,'Word copy','Replacement')
        if not ok:return
        try:
            data,count=patch_word(src,old,new)
            if not count:return QMessageBox.information(self,'Word copy','No single-run matches.')
            if QMessageBox.question(self,'Word copy',f'Replace {count} occurrences of “{old}” with “{new}” in a new copy of the chosen file? Editor changes are separate.')!=QMessageBox.Yes:return
            dest,_=QFileDialog.getSaveFileName(self,'New filename','','Word (*.docx)')
            if dest:
                with open(dest if dest.lower().endswith('.docx') else dest+'.docx','xb') as f:f.write(data)
        except Exception as exc:QMessageBox.warning(self,'Word copy failed',str(exc))

    def ruler_dialog(self):
        from .ruler import Ruler
        d=QDialog(self)
        d.setWindowTitle('Drag margin handles · '+self.unit)
        col=QVBoxLayout(d)
        page=Ruler(self.settings,self.unit)
        col.addWidget(page)
        ok=QPushButton('Apply margins')
        ok.clicked.connect(d.accept)
        col.addWidget(ok)
        if d.exec():
            self.settings.update(page.s)
            self.dirty()

