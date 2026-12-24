"""The welcome screen is a UI pane, never a frame submitted for inference."""
from PySide6.QtCore import Qt, QRect, QPoint
from PySide6.QtGui import QPixmap, QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from rope.qt.yadi_studio import ROOT, MEDIA, button

class Welcome(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(355,232)
        self.pix=QPixmap(str(ROOT/"Examples/Faces/Yadi-m5.png"))
        if self.pix.isNull():
            self.pix=QPixmap(str(MEDIA/"yadi.png"))
        self.sample=ROOT/"Examples/Media/Yadi-4022.JPEG"
        self.lay=QVBoxLayout(self)
        self.lay.setContentsMargins(32,18,20,18)
        self.lay.setSpacing(8)
        self.lay.addStretch()
        label=QLabel("YADI    /    PORTRAIT STUDIO")
        label.setStyleSheet("color:#b3affc;font:600 11px 'Segoe UI';letter-spacing:1px;")
        self.lay.addWidget(label)
        title=QLabel("Rope Yadi")
        title.setStyleSheet("color:#faf9ff;font:700 38px 'Segoe UI';")
        self.lay.addWidget(title)
        self.copy=QLabel("选择左侧素材，或从屏幕取景。")
        self.copy.setStyleSheet("color:#c5c4d8; font-size:13px;")
        self.lay.addWidget(self.copy)
        self.lay.addSpacing(12)
        self.open_btn=button("YADI示例" if self.sample.exists() else "打开媒体文件夹  →",
                             "primary","打开本机示例图片，不会自动执行换脸",self.open_sample)
        self.lay.addWidget(self.open_btn,0,Qt.AlignLeft)
        self.lay.addStretch()

    def open_sample(self):
        if self.sample.exists():
            self.window()._on_target_media_clicked(str(self.sample))
        else:
            self.window()._on_pick_videos_folder()

    def resizeEvent(self,e):
        compact = self.width() < 530
        self.lay.setContentsMargins(18 if compact else 38,12,8,12)
        self.copy.setVisible(not compact)
        super().resizeEvent(e)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor("#161528"))
        if not self.pix.isNull():
            pane=QRect(int(w*.43),0,int(w*.57)+1,h)
            size=self.pix.size().scaled(pane.size(),Qt.KeepAspectRatioByExpanding)
            target=QRect(QPoint(pane.x()+(pane.width()-size.width())//2,
                                int((pane.height()-size.height())*.32)),size)
            p.drawPixmap(target,self.pix)
        fade=QLinearGradient(0,0,w,0)
        for pos,colour in [(0,"#1a192d"),(.3,"#211f39"),(.43,"#211f39"),(.54,"#b7211f39"),(.73,"#00211f39")]:
            fade.setColorAt(pos,QColor(colour))
        p.fillRect(self.rect(),fade)
        p.end()
