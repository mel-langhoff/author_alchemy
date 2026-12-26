"""Small animated portrait painted from the original transparent artwork."""
import math
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QPointF,QRectF
from PySide6.QtGui import QPainter,QPixmap,QColor,QPen
from PySide6.QtWidgets import QWidget

class Raven(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(168,156)
        self.pix=QPixmap(str(Path(__file__).parent/'assets'/'norbert.png'))
        self.tick=0
        self.mood='ready'
        self.motion=True
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.advance)

    def showEvent(self,event):
        if self.motion:self.timer.start(50)

    def hideEvent(self,event):
        self.timer.stop()

    def advance(self):
        self.tick+=1
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        t=self.tick*.05 if self.motion else 0
        thinking=self.mood=='thinking'
        happy=self.mood=='happy'
        sleepy=self.mood=='sleep'
        p.translate(84,78+math.sin(t*2)*2-(abs(math.sin(t*6))*6 if happy else 0))
        p.rotate(9 if sleepy else (-8+math.sin(t*4)*4 if thinking else math.sin(t*1.3)*2))
        p.scale(.411,.411)
        p.translate(-170,-170)
        p.drawPixmap(0,0,340,340,self.pix)
        if sleepy or (self.motion and self.tick%91 in (86,87,88)):
            for x,y,r in [(155,101,22),(231,83,17)]:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor('#21182b'))
                p.drawEllipse(QPointF(x,y),r,r)
                p.setPen(QPen(QColor('#ad849f'),3))
                p.drawArc(QRectF(x-r+5,y-8,2*r-10,14),180*16,180*16)
        p.setPen(QPen(QColor('#ffd681'),4))
        if happy:
            for i,(x,y) in enumerate([(48,42),(294,54),(320,225)]):
                n=10+5*math.sin(t*6+i)
                p.drawLine(QPointF(x-n,y),QPointF(x+n,y))
                p.drawLine(QPointF(x,y-n),QPointF(x,y+n))
        elif thinking:
            for i in range(3):
                p.drawEllipse(QPointF(24+i*20,42+6*math.sin(t*6+i)),4,4)
        p.end()
