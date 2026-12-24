import sys,os,ctypes
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QPainter,QColor
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from rope.qt.widgets.capture_viewfinder import CaptureViewfinder,pixel_bbox
from rope.qt.window_capture import _MssBackend
import numpy as np
from ctypes import wintypes
class Pattern(QWidget):
    def paintEvent(self, ev):
        p=QPainter(self)
        p.scale(1/self.devicePixelRatioF(),1/self.devicePixelRatioF())
        for i in range(0,1600):
            p.fillRect(i,0,1,800,QColor(i%251,(i//251)*35,100))
        for i in range(0,800):
            p.fillRect(0,i,1480,1,QColor(0,0,i%251,128))
        p.end()
def bounds(w):
    p=wintypes.POINT()
    r=wintypes.RECT()
    hwnd=int(w.winId())
    assert ctypes.windll.user32.GetClientRect(hwnd,ctypes.byref(r))
    assert ctypes.windll.user32.ClientToScreen(hwnd,ctypes.byref(p))
    return dict(left=p.x,top=p.y,width=r.right,height=r.bottom)
app=QApplication([])
app.setStyleSheet(Path("rope/qt/rope.qss").read_text(encoding="utf-8"))
back=Pattern(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
back.setAttribute(Qt.WA_ShowWithoutActivating,True)
back.setGeometry(60,80,760,485)
back.show()
QTest.qWait(140)
cam=_MssBackend()
vf=CaptureViewfinder()
vf.setAttribute(Qt.WA_ShowWithoutActivating,True)
try:
    for x,y,w,h,lock in [(123,161,300,193,False),(316,206,362,236,False),(241,199,361,191,True)]:
        vf.hide()
        QTest.qWait(90)
        b=bounds(back)
        baseline=cam.grab(b)
        vf.setGeometry(x,y,w,h)
        vf.set_locked(lock)
        vf.show()
        QTest.qWait(110)
        v=bounds(vf)
        box=vf.get_capture_bbox()
        scale=vf.devicePixelRatioF()
        dx=box['left']-b['left']
        dy=box['top']-b['top']
        expected=baseline[dy:dy+box['height'],dx:dx+box['width']]
        got=cam.grab(box)
        assert expected.shape==got.shape
        dif=(expected!=got).any(2)
        full=cam.grab(v)
        rows,cols=np.where((full[:,:,2]>235)&(full[:,:,0]<135) if not lock else (full[:,:,0]>245)&(full[:,:,2]<20))
        expected_inset=round(4*scale)
        print('DPR',scale,'native',v,'ROI',box,'mismatch',int(dif.sum()),'max row',int(dif.sum(1).max()),'max col',int(dif.sum(0).max()),'border',len(rows),flush=True)
        assert len(rows)>0 and (v['left']+expected_inset,v['top']+expected_inset)==(box['left'],box['top'])
        assert not dif.any()
    vf.hide()
    assert vf.get_capture_bbox() is None
    assert pixel_bbox(-1900,300,900,660,4,1.5)==dict(left=-1894,top=306,width=888,height=648)
finally:
    vf.close()
    back.close()
    cam.close()
