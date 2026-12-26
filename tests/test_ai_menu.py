import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication,QComboBox,QPushButton
from author_alchemy.app import Studio

app=QApplication.instance() or QApplication([])

def test_model_menu():
    window=Studio()
    dock=window.norbert
    # Only the personality and proposed action pickers remain in the sidebar.
    assert set(dock.widget().findChildren(QComboBox))=={dock.tone,dock.choice}
    assert all(button.text() not in ('Refresh','Import GGUF') for button in dock.widget().findChildren(QPushButton))
    assert dock.ai_menu in [a.menu() for a in window.menuBar().actions()]
    assert dock.selected_model is None
    dock.runtime.models=['another:latest','qwen3:8b']
    dock.models_found(dock.runtime.models)
    assert dock.selected_model=='qwen3:8b'
    assert dock.model_group.checkedAction().data()=='qwen3:8b'
    dock.model_menu.actions()[0].trigger()
    assert dock.selected_model=='another:latest'
    dock.models_found(dock.runtime.models)
    assert dock.selected_model=='another:latest'
    dock.runtime.models=['qwen3:8b']
    dock.models_found(dock.runtime.models)
    assert dock.model_group.checkedAction().data()=='qwen3:8b'
    dock.runtime.models=[]
    dock.models_found([])
    assert dock.selected_model is None
    assert not dock.model_menu.actions()[0].isEnabled()

def test_menu_refresh_and_import(monkeypatch):
    window=Studio()
    dock=window.norbert
    calls=[]
    monkeypatch.setattr(dock.runtime,'start',lambda:calls.append('refresh'))
    monkeypatch.setattr(dock,'import_model',lambda:calls.append('import'))
    for label in ('Refresh local models','Import local GGUF…'):
        next(a for a in dock.ai_menu.actions() if a.text()==label).trigger()
    assert calls==['refresh','import']
