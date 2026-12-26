from io import BytesIO
from zipfile import ZipFile
from uuid import uuid4
from datetime import datetime,timezone
from html import escape
import base64
from .publishing import blocks,heading

def epub_bytes(doc,info):
    title=escape(info.get('title') or 'Untitled')
    author=escape(info.get('author',''))
    uid=uuid4()
    stamp=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    out=BytesIO()
    with ZipFile(out,'w') as z:
        z.writestr('mimetype','application/epub+zip')
        z.writestr('META-INF/container.xml','<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        body=[]
        nav=[]
        images=[]
        for i,b in enumerate(blocks(doc)):
            it=b.begin()
            parts=[]
            while not it.atEnd():
                frag=it.fragment()
                f=frag.charFormat()
                t=escape(frag.text())
                if f.isImageFormat():
                    name=f.toImageFormat().name()
                    if not name.startswith('data:image/'):raise ValueError('Reinsert external images with Insert > Image.')
                    mime=name.split(';')[0][5:]
                    img=f'img{len(images)}'
                    file=img+'.'+mime.split('/')[1]
                    z.writestr(file,base64.b64decode(name.split(',',1)[1]))
                    images.append(f'<item id="{img}" href="{file}" media-type="{mime}"/>')
                    t=f'<img src="{file}" alt="Illustration" style="max-width:100%"/>'
                if f.fontItalic():t='<em>'+t+'</em>'
                if f.fontWeight()>=600:t='<strong>'+t+'</strong>'
                if f.anchorHref().startswith(('http://','https://')):t=f'<a href="{escape(f.anchorHref())}">{t}</a>'
                parts.append(t)
                it+=1
            tag='h1' if heading.match(b.text()) else 'p'
            if tag=='h1':nav.append(f'<li><a href="text.xhtml#p{i}">{escape(b.text())}</a></li>')
            body.append(f'<{tag} id="p{i}">'+''.join(parts)+f'</{tag}>')
        def page(content):
            return f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en"><head><title>{title}</title></head><body>{content}</body></html>'
        z.writestr('text.xhtml',page(''.join(body)))
        z.writestr('nav.xhtml',page('<nav epub:type="toc"><h1>Contents</h1><ol>'+(''.join(nav) or f'<li><a href="text.xhtml">{title}</a></li>')+'</ol></nav>'))
        z.writestr('book.opf',f'''<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">urn:uuid:{uid}</dc:identifier><dc:title>{title}</dc:title><dc:creator>{author}</dc:creator><dc:language>en</dc:language><meta property="dcterms:modified">{stamp}</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="text" href="text.xhtml" media-type="application/xhtml+xml"/>{''.join(images)}</manifest><spine><itemref idref="text"/></spine></package>''')
    return out.getvalue()
