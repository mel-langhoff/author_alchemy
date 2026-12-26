import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from author_alchemy import publishing as pub
from author_alchemy.app import QApplication
import test_alpha, test_workshop
app=QApplication.instance() or QApplication([])

def test_missing_body(monkeypatch):
    original=pub._readable
    def simulate(page,rect,lines):
        if page.rect.width<400:return False
        return original(page,rect,lines)
    monkeypatch.setattr(pub,'_readable',simulate)
    test_alpha.test_pdf()
    test_alpha.test_margins()
    test_workshop.test_book()
