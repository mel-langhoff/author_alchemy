from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter,QColor
from PySide6.QtCore import QRectF,Qt

class Ruler(QWidget):
    def __init__(self,settings,unit):
        super().__init__()
        self.s=settings.copy()
        self.unit=unit
        self.setFixedSize(560,570)
        self.active=None
        self.z=min(440/self.s['width'],440/self.s['height'])
        self.w=self.s['width']*self.z
        self.h=self.s['height']*self.z

    def positions(self):
        return [self.s['inside']*self.z,self.w-self.s['outside']*self.z,self.s['top']*self.z,self.h-self.s['bottom']*self.z]

    def paintEvent(self,event):
        p=QPainter(self)
        p.translate(65,55)
        p.fillRect(QRectF(0,0,self.w,self.h),QColor('#f5e8cb'))
        factor=2.54 if self.unit=='cm' else 1
        p.setPen(QColor('#e9c988'))
        for direction,extent in enumerate([self.w,self.h]):
            for i in range(int(extent*factor/self.z)+1):
                v=round(i*self.z/factor)
                if direction:p.drawText(-35,v+4,str(i))
                else:p.drawText(v-4,-20,str(i))
        a,b,c,d=self.positions()
        p.fillRect(QRectF(a+self.s['gutter']*self.z,c,b-a-self.s['gutter']*self.z,d-c),QColor('#d0bc92'))
        p.setPen(QColor('#873d21'))
        for x in (a,b):p.drawLine(round(x),-8,round(x),round(self.h))
        for y in (c,d):p.drawLine(-8,round(y),round(self.w),round(y))
        p.setPen(QColor('#f2d7a3'))
        p.drawText(-45,478,'   '.join(f'{name} {self.s[k]*factor:.2f}' for name,k in zip(['Left','Right','Top','Bottom'],['inside','outside','top','bottom']))+' '+self.unit)
        p.drawText(-45,502,'Right-hand page · binding gutter included in shaded area offset')

    def mousePressEvent(self,event):
        x,y=event.position().x()-65,event.position().y()-55
        distances=[abs(pos-(x if i<2 else y)) for i,pos in enumerate(self.positions())]
        if min(distances)<13:self.active=distances.index(min(distances))

    def mouseReleaseEvent(self,event):self.active=None

    def mouseMoveEvent(self,event):
        if self.active is None:return
        x,y=event.position().x()-65,event.position().y()-55
        i=self.active
        keys=['inside','outside','top','bottom']
        upper=(self.s['width']-self.s['gutter'] if i<2 else self.s['height'])-self.s[keys[i^1]]-2
        self.s[keys[i]]=max(.4,min(upper,round([x,self.w-x,y,self.h-y][i]/self.z,3)))
        self.update()
