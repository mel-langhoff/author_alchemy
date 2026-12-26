import re, tempfile
from pathlib import Path
import pymupdf as fitz
from PySide6.QtGui import QTextCursor, QTextCharFormat, QFont
from PySide6.QtCore import QSizeF
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtGui import QPageSize,QPageLayout
from PySide6.QtCore import QMarginsF
from docx import Document
from docx.shared import Inches,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

heading=re.compile(r'^\s*chapter\s+(?:\d+|[ivxlcdm]+|one|two|three|four|five|six|seven|eight|nine|ten)\b',re.I)

def blocks(doc):
    b=doc.begin()
    while b.isValid():
        yield b
        b=b.next()

def import_word(path):
    from PySide6.QtGui import QTextDocument
    d=Document(path)
    out=QTextDocument()
    c=QTextCursor(out)
    for i,p in enumerate(d.paragraphs):
        if i: c.insertBlock()
        if p.alignment is not None:
            from PySide6.QtCore import Qt
            f=c.blockFormat()
            f.setAlignment([Qt.AlignLeft,Qt.AlignHCenter,Qt.AlignRight,Qt.AlignJustify][min(int(p.alignment),3)])
            c.setBlockFormat(f)
        for r in p.runs:
            f=QTextCharFormat()
            if r.bold: f.setFontWeight(QFont.Bold)
            if r.italic: f.setFontItalic(True)
            if r.underline: f.setFontUnderline(True)
            if r.font.name: f.setFontFamilies([r.font.name])
            if r.font.size: f.setFontPointSize(r.font.size.pt)
            c.insertText(r.text,f)
    return out.toHtml()

def apply_changes(editor,changes):
    text=editor.toPlainText()
    # Qt cursor positions count UTF-16 code units.
    offsets=[0]
    for ch in text: offsets.append(offsets[-1]+1+(ord(ch)>65535))
    c=editor.textCursor()
    c.beginEditBlock()
    for start,end,new in sorted(changes,reverse=True):
        c.setPosition(offsets[start])
        c.setPosition(offsets[start]+1,QTextCursor.KeepAnchor)
        style=c.charFormat()
        c.setPosition(offsets[start])
        c.setPosition(offsets[end],QTextCursor.KeepAnchor)
        c.insertText(new,style)
    c.endEditBlock()

def field(p,code):
    node=OxmlElement('w:fldSimple')
    node.set(qn('w:instr'),code)
    p._p.append(node)

def configure(doc,s):
    sec=doc.sections[0]
    for attr,key in [('page_width','width'),('page_height','height'),('left_margin','inside'),('right_margin','outside'),('top_margin','top'),('bottom_margin','bottom'),('gutter','gutter')]:
        setattr(sec,attr, Inches(s[key]))
    if s.get('mirror',True): doc.settings.element.append(OxmlElement('w:mirrorMargins'))
    sec.footer_distance=Inches(s['bottom']*.35)
    if s.get('even') or s.get('odd'):
        doc.settings.odd_and_even_pages_header_footer=True
        sec.header.paragraphs[0].text=s.get('odd','')
        sec.even_page_header.paragraphs[0].text=s.get('even','')
        sec.header_distance=Inches(s['top']*.35)
        even=sec.even_page_footer.paragraphs[0]
        even.text=s.get('footer','')+' '
        if s['numbers']:field(even,'PAGE')
    sec.footer.paragraphs[0].text=s.get('footer','')+' '
    if s['numbers']:
        p=sec.footer.paragraphs[0]
        p.alignment=1
        field(p,'PAGE')
    if s['toc']:
        doc.add_heading('Contents',0)
        field(doc.add_paragraph(),r'TOC \o "1-1" \h')
        doc.add_page_break()
        update=OxmlElement('w:updateFields')
        update.set(qn('w:val'),'true')
        doc.settings.element.append(update)

def pdf_bytes(source,s):
    w,h,inside,outside,top,bottom,gutter=[72*s[k] for k in ('width','height','inside','outside','top','bottom','gutter')]
    width=w-inside-outside-gutter
    height=h-top-bottom
    doc=source.clone()
    from PySide6.QtGui import QTextFormat,QTextOption
    opt=doc.defaultTextOption()
    opt.setFlags(QTextOption.Flag(0))
    doc.setDefaultTextOption(opt)
    if s.get('recto'):
        for block in blocks(doc):
            if block.position() and heading.match(block.text()):
                f=block.blockFormat()
                f.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
                QTextCursor(block).setBlockFormat(f)
    doc.setDocumentMargin(0)
    # Paginate the body once. Compose margins and contents on separate sheets.
    from PySide6.QtGui import QPainter,QPageSize,QPdfWriter
    from PySide6.QtCore import QRectF
    with tempfile.TemporaryDirectory() as folder:
        path=str(Path(folder)/'body.pdf')
        writer=QPdfWriter(path)
        writer.setResolution(96)
        writer.setPageSize(QPageSize(QSizeF(width,height),QPageSize.Point))
        writer.setPageMargins(QMarginsF(0,0,0,0))
        size=QSizeF(writer.width(),writer.height())
        doc.setPageSize(size)
        index=[(b.text().strip(),int(doc.documentLayout().blockBoundingRect(b).top()//size.height())) for b in blocks(doc) if heading.match(b.text())]
        doc.pageCount()
        lines=_line_pages(doc,size)
        painter=QPainter(writer)
        for n in range(doc.pageCount()):
            if n: writer.newPage()
            painter.save()
            painter.translate(0,-n*size.height())
            doc.drawContents(painter,QRectF(0,n*size.height(),size.width(),size.height()))
            painter.restore()
        painter.end()
        del writer
        body=fitz.open(stream=Path(path).read_bytes(),filetype='pdf')
    result=fitz.open()
    rows=max(1,int((height-44)//19))
    front=((len(index)+rows-1)//rows if s['toc'] else 0)
    starts={n for _,n in index}
    actual={}
    count=front
    for n in range(len(body)):
        if s.get('recto') and n in starts and count%2:count+=1
        actual[n]=count
        count+=1
    def number(i):
        if not s.get('roman'):return str(i+1)
        if i>=front:return str(i-front+1)
        roman=''
        value=i+1
        for step,symbol in [(1000,'m'),(900,'cm'),(500,'d'),(400,'cd'),(100,'c'),(90,'xc'),(50,'l'),(40,'xl'),(10,'x'),(9,'ix'),(5,'v'),(4,'iv'),(1,'i')]:
            roman+=symbol*(value//step)
            value%=step
        return roman
    def sheet(i):
        page=result.new_page(width=w,height=h)
        x=outside if i%2 and s.get("mirror",True) else inside+gutter
        header=s.get('even' if i%2 else 'odd','')
        if header:page.insert_textbox((x,2,x+width,top),header,fontsize=9,align=1)
        foot='   '.join(v for v in [s.get('footer',''),number(i) if s['numbers'] else ''] if v)
        if foot: page.insert_textbox((x,h-bottom*.75,x+width,h),foot,fontsize=10,align=1)
        return page,x
    for i in range(front):
        page,x=sheet(i)
        page.insert_text((x,top+20),'Contents',fontname='tiro',fontsize=19)
        for j,(name,n) in enumerate(index[i*rows:(i+1)*rows]):
            while fitz.get_text_length(name,fontsize=10)>width-38: name=name[:-1]
            y=top+43+j*19
            page.insert_text((x,y),name,fontsize=10)
            page.insert_text((x+width-30,y),number(actual[n]),fontsize=10)
    recovered=False
    for i in range(len(body)):
        while len(result)<actual[i]:result.new_page(width=w,height=h)
        page,x=sheet(actual[i])
        rect=fitz.Rect(x,top,x+width,top+height)
        if body[i].get_contents() and _readable(body[i],body[i].rect,lines[i]):
            page.show_pdf_page(rect,body,i)
            if _readable(page,rect,lines[i]):continue
            result.delete_page(-1)
            page,x=sheet(actual[i])
        if lines[i]:
            if '\ufffc' in doc.toPlainText():
                raise ValueError('PDF rendering failed with embedded objects. Export blocked to avoid losing illustrations.')
            recovered=True
            _draw_text(page,rect,lines[i],size)
            if not _readable(page,rect,lines[i]):
                raise ValueError('PDF body text is missing. Export blocked.')
    if recovered:result.set_metadata({"subject":"Author Alchemy text recovery"})
    if index: result.set_toc([[1,name,actual[n]+1] for name,n in index])
    return result.tobytes(garbage=1,deflate=True)

def _line_pages(doc,size):
    """Preserve Qt line boundaries including non-BMP UTF-16 positions."""
    pages=[[] for _ in range(doc.pageCount())]
    for b in blocks(doc):
        origin=doc.documentLayout().blockBoundingRect(b).topLeft()
        layout=b.layout()
        raw=b.text().encode('utf-16-le')
        for j in range(layout.lineCount()):
            line=layout.lineAt(j)
            start=line.textStart()
            value=raw[2*start:2*(start+line.textLength())].decode('utf-16-le').strip()
            if not value:continue
            y=origin.y()+line.y()
            page=int(y//size.height())
            if 0<=page<len(pages):
                pages[page].append((line,origin.x(),y-page*size.height(),value))
    return pages

def _readable(page,rect,lines):
    if not lines:return True
    import unicodedata
    def clean(s):
        return ''.join(c for c in unicodedata.normalize('NFKC',s) if c.isalnum())
    expected=clean(''.join(row[-1] for row in lines))
    if not expected:return True
    actual=clean(page.get_text('text',clip=rect))
    return bool(actual) and len(actual)>=len(expected)*.8

def _draw_text(page,rect,lines,size):
    """Independent vector fallback for text-only left-to-right manuscripts."""
    import os
    candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name for name in ('georgia.ttf','times.ttf','arial.ttf')]
    candidates.append(Path('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'))
    file=next((p for p in candidates if p.is_file()),None)
    font=fitz.Font(fontfile=str(file)) if file else fitz.Font('tiro')
    sx,sy=rect.width/size.width(),rect.height/size.height()
    writer=fitz.TextWriter(page.rect)
    for line,left,y,text in lines:
        text=text.replace('\t',' ').replace('\u2028','')
        if not text:continue
        x=rect.x0+(left+line.naturalTextRect().left())*sx
        width=min(rect.x1-x,line.naturalTextWidth()*sx)
        fs=min(line.height()*sy/(font.ascender-font.descender),width/max(.01,font.text_length(text,fontsize=1)))
        if fs<=0:raise ValueError('No printable space for a line. Check margins.')
        writer.append((x,rect.y0+y*sy+font.ascender*fs),text,font=font,fontsize=fs)
    writer.write_text(page)
