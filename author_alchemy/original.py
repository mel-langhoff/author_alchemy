"""Edit individual text nodes while retaining the rest of the DOCX package."""
from zipfile import ZipFile
from io import BytesIO
from lxml import etree
from docx.oxml.ns import qn

def patch_word(path,old,new):
    if not old or old==new:raise ValueError('Use distinct search and replacement values.')
    buffer=BytesIO()
    count=0
    with ZipFile(path) as source,ZipFile(buffer,'w') as out:
        for item in source.infolist():
            data=source.read(item)
            if item.filename=='word/document.xml':
                root=etree.fromstring(data,etree.XMLParser(resolve_entities=False,no_network=True))
                for node in root.iter(qn('w:t')):
                    if node.text and old in node.text:
                        count+=node.text.count(old)
                        node.text=node.text.replace(old,new)
                        node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
                data=etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
            out.writestr(item,data)
    return buffer.getvalue(),count
