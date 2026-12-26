"""Private, offline read-aloud player using installed Windows desktop voices."""
import base64
import os
import re
import sys
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, QProcess, Signal, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLabel,
    QPushButton, QProgressBar, QSpinBox, QPlainTextEdit,
)

SCOPES = ('Entire manuscript', 'Current chapter', 'Selected text', 'From cursor')


def spoken_scope(editor, headings, scope):
    """Copy body text for a reading session, without changing editor selection."""
    c = editor.textCursor()
    doc = editor.document()
    end = doc.characterCount() - 1
    position = c.selectionStart() if c.hasSelection() else c.position()
    if scope == 'Selected text':
        if not c.hasSelection():
            return ''
        start, stop = c.selectionStart(), c.selectionEnd()
    elif scope == 'From cursor':
        start, stop = position, end
    elif scope == 'Current chapter':
        start = max((p for p in headings if p <= position), default=0)
        stop = min((p for p in headings if p > position), default=end)
    else:
        start, stop = 0, end
    c = QTextCursor(doc)
    c.setPosition(start)
    c.setPosition(stop, QTextCursor.KeepAnchor)
    return c.selectedText().replace('\u2029', '\n').replace('\u2028', '\n').replace('\ufffc', ' ')


def chunks(text, limit=850):
    """Keep words intact. Prefer paragraph and sentence boundaries."""
    if limit < 1:
        raise ValueError('Invalid chunk size')
    pieces = []
    for paragraph in text.splitlines():
        paragraph = paragraph.strip()
        while len(paragraph) > limit:
            prefix = paragraph[:limit + 1]
            breaks = list(re.finditer(r'[.!?…]["”’\']?\s+', prefix))
            if breaks and breaks[-1].end() > limit // 3:
                cut = breaks[-1].end()
            else:
                breaks = list(re.finditer(r'\s+', prefix))
                if breaks:
                    cut = breaks[-1].end()
                else:
                    match = re.search(r'\s+', paragraph[limit:])
                    cut = limit + match.end() if match else len(paragraph)
            pieces.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].lstrip()
        if paragraph:
            pieces.append(paragraph)
    return pieces


def encoded(value):
    return base64.b64encode(value.encode('utf-8')).decode('ascii')


def decoded(value):
    return base64.b64decode(value, validate=True).decode('utf-8')


class WindowsSpeech(QObject):
    voices_ready = Signal(list, str)
    event = Signal(str, str, str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.readyReadStandardError.connect(self.drain_errors)
        self.process.finished.connect(self.exited)
        self.process.errorOccurred.connect(self.process_error)
        self.buffer = b''
        self.voices = []
        self.default = ''
        self.ready = False
        self.ending = False
        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self.timed_out)

    def command(self):
        if os.name != 'nt':
            raise RuntimeError('Read aloud uses installed Windows voices. The speech engine is unavailable on this OS.')
        return sys.executable, ['-u', str(Path(__file__).with_name('speech_worker.py'))]

    def start(self):
        if self.process.state() != QProcess.NotRunning:
            return
        self.buffer = b''
        self.voices = []
        self.default = ''
        self.ready = False
        self.ending = False
        try:
            program, arguments = self.command()
        except (OSError, RuntimeError) as exc:
            self.failed.emit(str(exc))
            return
        self.process.start(program, arguments)
        self.watchdog.start(15000)

    def drain_errors(self):
        # Never put the manuscript or arbitrary process output in log files.
        self.process.readAllStandardError()

    def read_output(self):
        self.buffer += bytes(self.process.readAllStandardOutput())
        if len(self.buffer) > 65536:
            self.shutdown()
            self.failed.emit('The voice engine returned invalid output.')
            return
        while b'\n' in self.buffer:
            raw, self.buffer = self.buffer.split(b'\n', 1)
            try:
                fields = raw.rstrip(b'\r').decode('ascii').split('\t')
                kind = fields[0]
                if kind == 'VOICE' and len(fields) == 2:
                    self.voices.append(decoded(fields[1]))
                elif kind == 'DEFAULT' and len(fields) == 2:
                    self.default = decoded(fields[1])
                elif kind == 'READY':
                    self.watchdog.stop()
                    self.ready = True
                    self.voices_ready.emit(list(dict.fromkeys(self.voices)), self.default)
                elif kind in ('STARTED','DONE','PAUSED','RESUMED','CANCELLED') and len(fields) == 2:
                    self.event.emit(kind, fields[1], '')
                elif kind == 'FATAL' and len(fields) == 2:
                    self.watchdog.stop()
                    self.failed.emit(decoded(fields[1]))
                    return
                elif kind == 'ERROR' and len(fields) == 3:
                    self.event.emit(kind, fields[1], decoded(fields[2]))
            except (UnicodeError, ValueError):
                continue

    def send(self, *fields):
        if not self.ready or self.process.state() != QProcess.Running:
            return False
        return self.process.write(('\t'.join(fields) + '\n').encode('ascii')) >= 0

    def speak(self, token, text, voice, rate):
        return self.send('SPEAK', token, encoded(voice), str(rate), encoded(text))

    def pause(self, token):
        return self.send('PAUSE', token)

    def resume(self, token):
        return self.send('RESUME', token)

    def timed_out(self):
        self.shutdown()
        self.failed.emit('Windows speech did not initialize. Check local desktop voices or audio output.')

    def exited(self, *_):
        self.watchdog.stop()
        self.ready = False
        if not self.ending:
            self.failed.emit('Windows speech stopped. Check that a desktop voice and an audio output are installed.')

    def process_error(self, *_):
        self.watchdog.stop()
        self.ready = False
        if not self.ending:
            self.failed.emit('Could not start the Windows voice engine.')

    def shutdown(self):
        # Kill our private process immediately so the voice really stops.
        self.ending = True
        self.watchdog.stop()
        if self.process.state() != QProcess.NotRunning:
            if self.ready:
                self.send('QUIT')
            self.process.closeWriteChannel()
            if not self.process.waitForFinished(600):
                self.process.kill()
                self.process.waitForFinished(1500)
        self.ready = False
        self.buffer = b''


class ReadAloud(QDialog):
    def __init__(self, host, backend=None):
        super().__init__(host)
        self.host = host
        self.setWindowTitle('Norbert · Read aloud')
        self.setModal(False)
        self.resize(520, 410)
        self.backend = backend or WindowsSpeech(self)
        self.backend.voices_ready.connect(self.ready)
        self.backend.event.connect(self.handle)
        self.backend.failed.connect(self.fail)
        self.active = False
        self.paused = False
        self.pause_requested = False
        self.starting = False
        self.token = None
        self.parts = []
        self.testing = False
        self.index = 0
        col = QVBoxLayout(self)
        form = QFormLayout()
        col.addLayout(form)
        self.scope = QComboBox()
        self.scope.addItems(SCOPES)
        form.addRow('Read', self.scope)
        self.voice = QComboBox()
        self.voice.addItem('Windows default', '')
        form.addRow('Voice', self.voice)
        self.rate = QSpinBox()
        self.rate.setRange(-5, 5)
        self.rate.setValue(0)
        self.rate.setToolTip('Windows speech rate: −5 slower, 0 normal, +5 faster')
        form.addRow('Speed (0 = normal)', self.rate)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        col.addWidget(self.progress)
        self.current = QPlainTextEdit()
        self.current.setReadOnly(True)
        self.current.setPlaceholderText('Current passage')
        col.addWidget(self.current, 1)
        self.status = QLabel('Play to read a copy of the manuscript as it appears now.')
        self.status.setWordWrap(True)
        col.addWidget(self.status)
        row = QHBoxLayout()
        col.addLayout(row)
        self.play_button = QPushButton('Play')
        self.play_button.clicked.connect(self.play)
        self.test_button=QPushButton('Test voice')
        self.test_button.clicked.connect(self.test_voice)
        self.pause_button = QPushButton('Pause')
        self.pause_button.clicked.connect(self.toggle_pause)
        self.stop_button = QPushButton('Stop')
        self.stop_button.clicked.connect(self.stop)
        close = QPushButton('Close')
        close.clicked.connect(self.reject)
        for b in (self.play_button, self.test_button, self.pause_button, self.stop_button, close):
            row.addWidget(b)
        self.controls()

    def controls(self):
        self.play_button.setEnabled(not self.active)
        self.test_button.setEnabled(not self.active)
        self.pause_button.setEnabled(self.active and not self.starting and bool(self.token or self.pause_requested))
        self.pause_button.setText('Resume' if self.pause_requested else 'Pause')
        self.stop_button.setEnabled(self.active)
        for w in (self.scope, self.voice, self.rate):
            w.setEnabled(not self.active)

    def open_player(self):
        if not self.isVisible() and not self.active and not self.holding_progress():
            self.scope.setCurrentText('Selected text' if self.host.editor.textCursor().hasSelection() else 'Entire manuscript')
        self.show()
        self.raise_()
        self.activateWindow()
        if not self.backend.ready and not self.starting:
            self.backend.start()

    def holding_progress(self):
        return bool(self.parts)

    def ready(self, voices, default):
        previous = self.voice.currentData()
        self.voice.clear()
        self.voice.addItem('Windows default', '')
        for name in voices:
            self.voice.addItem(name, name)
        if previous:
            i = self.voice.findData(previous)
            if i >= 0:
                self.voice.setCurrentIndex(i)
        elif default:
            i = self.voice.findData(default)
            if i >= 0:
                self.voice.setCurrentIndex(i)
        if self.active and self.starting:
            self.starting = False
            self.advance()
        elif not self.active:
            self.status.setText('Ready · uses installed Windows voices.')

    def play(self):
        if self.active:
            return
        text = spoken_scope(self.host.editor, self.host.locations, self.scope.currentText())
        self.parts = chunks(text)
        if not self.parts:
            self.status.setText('There is no readable text in this scope. Select text or choose the entire manuscript.')
            return
        self.testing = False
        self.begin()

    def test_voice(self):
        if self.active:return
        self.testing = True
        self.parts = ["Hello! I am Norbert, your literary familiar. Can you hear me?"]
        self.begin()

    def begin(self):
        self.index = 0
        self.progress.setRange(0, len(self.parts))
        self.progress.setValue(0)
        self.active = True
        self.paused = self.pause_requested = False
        self.starting = not self.backend.ready
        self.controls()
        if self.starting:
            self.status.setText('Preparing Windows speech…')
            self.backend.start()
        else:
            self.advance()

    def advance(self):
        if not self.active:
            return
        if self.index >= len(self.parts):
            self.token = None
            self.active = False
            self.paused = self.pause_requested = False
            self.status.setText('Voice test completed. If you heard nothing, check your Windows audio output and volume.' if self.testing else 'Finished reading.')
            self.controls()
            return
        if self.pause_requested:
            self.token = None
            self.paused = True
            self.status.setText('Paused between passages')
            self.controls()
            return
        self.token = uuid4().hex
        self.paused = False
        passage = self.parts[self.index]
        self.current.setPlainText(passage)
        self.status.setText(f'Reading part {self.index + 1:,} of {len(self.parts):,}')
        self.controls()
        if not self.backend.speak(self.token, passage, self.voice.currentData() or '', self.rate.value()):
            self.fail('Speech engine is unavailable. Press Play to try again.')

    def toggle_pause(self):
        if not self.active or self.starting:
            return
        if self.pause_requested:
            self.pause_requested = False
            self.paused = False
            if self.token is None:
                self.advance()
                return
            action = self.backend.resume
        elif self.token:
            self.pause_requested = True
            self.status.setText('Pausing…')
            action = self.backend.pause
        else:
            return
        self.controls()
        if not action(self.token):
            self.fail('Speech engine disconnected.')

    def handle(self, event, token, message):
        if not self.active or token != self.token:
            return
        if event == 'DONE':
            self.token = None
            self.index += 1
            self.progress.setValue(self.index)
            self.advance()
        elif event == 'PAUSED' and self.pause_requested:
            self.paused = True
            self.status.setText('Paused')
            self.controls()
        elif event == 'RESUMED' and not self.pause_requested:
            self.paused = False
            self.status.setText(f'Reading part {self.index + 1:,} of {len(self.parts):,}')
            self.controls()
        elif event == 'STARTED':
            self.status.setText(f'Windows voice speaking · part {self.index + 1:,} of {len(self.parts):,}')
        elif event == 'ERROR':
            self.fail(message or 'The voice engine could not read this passage.')
        elif event == 'CANCELLED':
            self.stop()

    def stop(self):
        self.active = self.paused = self.pause_requested = self.starting = False
        self.token = None
        self.backend.shutdown()
        self.status.setText('Stopped. Play starts a fresh reading session.')
        self.controls()

    def fail(self, message):
        self.stop()
        self.status.setText(message)

    def reset(self):
        self.stop()
        self.parts = []
        self.index = 0
        self.current.clear()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.scope.setCurrentIndex(0)

    def reject(self):
        self.stop()
        super().reject()

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)
