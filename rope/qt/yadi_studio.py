"""Rope Yadi navigation and non-blocking capture tools."""
from pathlib import Path
from PySide6.QtCore import Qt, QRect, QPoint, QTimer, QUrl
from PySide6.QtGui import QPixmap, QPainter, QImage, QColor, QPen, QDesktopServices, QIcon
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton,
                               QSizePolicy, QWidget)
from rope.yadi.profiles import PROFILES, NOTES, profile_name
from rope.yadi.windows import choices

MEDIA = Path(__file__).resolve().parents[1] / "media"
ROOT = MEDIA.parents[1]

def app_icon():
    return QIcon(str(MEDIA / "yadi.ico"))

def button(label, role, tip, action):
    btn = QPushButton(label)
    btn.setProperty("kind",role)
    btn.setToolTip(tip)
    btn.setCursor(Qt.PointingHandCursor)
    btn.clicked.connect(action)
    return btn

class Studio(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win=win
        self.before=None
        self.setObjectName("studio")
        self.setFixedHeight(62)
        lay=QHBoxLayout(self)
        lay.setContentsMargins(16,8,16,8)
        lay.setSpacing(6)
        icon=QLabel()
        icon.setPixmap(app_icon().pixmap(38,38))
        lay.addWidget(icon)
        name=QLabel("Rope Yadi")
        name.setObjectName("wordmark")
        lay.addWidget(name)
        lay.addSpacing(18)
        self.local=button("本地媒体","mode","打开左侧的图片或视频",self.to_local)
        self.region=button("区域捕获","mode","框选屏幕上的一块区域",self.to_region)
        self.client=button("窗口捕获  ▾","mode","选择应用窗口，跟随移动与缩放",self.menu)
        for btn in (self.local,self.region,self.client):
            btn.setCheckable(True)
            lay.addWidget(btn)
        lay.addStretch(1)
        self.readout=QLabel()
        self.readout.setObjectName("summary")
        self.readout.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.readout.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        lay.addWidget(self.readout,2)
        lay.addSpacing(6)
        self.buttons={}
        for key in PROFILES:
            btn=button(key,"preset",NOTES[key],lambda _,k=key:self.apply(k))
            btn.setCheckable(True)
            lay.addWidget(btn)
            self.buttons[key]=btn
        self.undo=button("撤销","plain","恢复上一次套用预设前的参数",self.revert)
        self.undo.setEnabled(False)
        lay.addWidget(self.undo)
        lay.addSpacing(5)
        lay.addWidget(button("输出目录","plain","打开当前输出文件夹",self.output))
        win._center_pane.preview_mode.hide()
        self.refresh()

    def output(self):
        folder=self.win.settings.saved_videos
        if not folder or not Path(folder).is_dir():
            self.win._on_pick_output_folder()
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(folder).resolve())))

    def to_local(self):
        if self.win.live.active:
            self.win._exit_capture_mode()
        self.refresh()

    def to_region(self):
        self.win.live.select(None)
        self.refresh()

    def menu(self):
        self.refresh()
        m=QMenu(self)
        m.addSection("选择要捕获的窗口")
        targets=choices()
        if not targets:
            m.addAction("没有找到可用的窗口").setEnabled(False)
        for t in targets:
            label=t.title.replace("&","&&")
            act=m.addAction(label[:55]+("…" if len(label)>55 else ""))
            act.triggered.connect(lambda _,target=t:self.choose(target))
        m.addSeparator()
        m.addAction("改用区域捕获",self.to_region)
        m.exec(self.client.mapToGlobal(QPoint(0,self.client.height()+4)))
        m.deleteLater()

    def choose(self,target):
        self.win.live.select(target)
        self.refresh()

    def refresh(self):
        live=self.win.live
        self.local.setChecked(not live.active)
        self.region.setChecked(live.active and live.target is None)
        self.client.setChecked(live.active and live.target is not None)
        p=self.win._params_pane.values
        active=profile_name(p)
        for k,b in self.buttons.items():
            b.setChecked(k==active)
        self.readout.setText(("自定义  ·  " if active=="自定义" else "")+
                             f"{p['SwapperTypeTextSel']} px   /   {p['CaptureFPSSlider']:.0f} FPS")
        self.readout.setToolTip("换脸分辨率 / 捕获帧率上限。预设保留素材配对和手动微调项。")

    def can_apply(self):
        w=self.win
        if w._is_playing or w._is_recording or getattr(w._center_pane,"loading_models",False):
            w._tooltip_label.setText("请先暂停视频或等待模型加载完成，再切换预设。")
            self.refresh()
            return False
        return True

    def apply(self,key):
        if not self.can_apply():
            return
        panel=self.win._params_pane
        self.before={k:panel.values[k] for k in PROFILES[key]}
        panel.apply_values(PROFILES[key],emit=True)
        self.undo.setEnabled(True)
        self.refresh()
        self.win._tooltip_label.setText(NOTES[key]+" 点击「保存参数」可在下次启动时沿用。")

    def revert(self):
        if self.before and self.can_apply():
            self.win._params_pane.apply_values(self.before,emit=True)
            self.before=None
            self.undo.setEnabled(False)
            self.win._tooltip_label.setText("已恢复切换前的设置")
            self.refresh()

class RegionOverlay(QWidget):
    """A translucent drawing surface, never takes or saves a desktop screenshot."""
    def __init__(self,screen,done):
        super().__init__(None, Qt.Tool|Qt.WindowStaysOnTopHint|Qt.FramelessWindowHint)
        self.done=done
        self.origin=None
        self.area=QRect()
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CrossCursor)
        self.setWindowTitle("框选取景区域")

    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            self.done(None)
        elif e.button()==Qt.LeftButton:
            self.origin=e.position().toPoint()

    def mouseMoveEvent(self,e):
        if self.origin is not None:
            self.area=QRect(self.origin,e.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton and self.origin is not None:
            self.mouseMoveEvent(e)
            if self.area.width()>=72 and self.area.height()>=72:
                self.done(QRect(self.mapToGlobal(self.area.topLeft()),self.area.size()))
            else:
                self.origin=None
                self.area=QRect()
                self.update()

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.done(None)

    def closeEvent(self,e):
        self.done(None)
        e.accept()

    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(10,13,25,120))
        if self.area.isValid():
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            p.fillRect(self.area,Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor("#70d2ff"),2))
            p.drawRect(self.area)
        label="拖动框选区域     ·     右键或 Esc 取消"
        if self.area.isValid():
            s=self.devicePixelRatioF()
            label=f"{round(self.area.width()*s)} × {round(self.area.height()*s)} px     ·     Esc 取消"
        box=QRect(self.width()//2-161,24,322,40)
        p.fillRect(box,QColor("#1b1c30"))
        p.setPen(Qt.white)
        p.drawText(box,Qt.AlignCenter,label)
        p.end()

class Monitor(QWidget):
    """Separate, aspect-fitted, control-free viewer. No additional model run."""
    def __init__(self):
        super().__init__()
        self.resize(720,450)
        self.setMinimumSize(200,140)
        self.setWindowIcon(app_icon())
        self.setWindowTitle("Rope Yadi · 独立预览")
        self.raw=None
        self.image=None
        self.setAttribute(Qt.WA_OpaquePaintEvent)
    def display(self,rgb):
        self.raw=rgb
        self.image=None if rgb is None else QImage(rgb.data,rgb.shape[1],rgb.shape[0],
                                                   rgb.strides[0],QImage.Format_RGB888)
        self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),Qt.black)
        if self.image is not None:
            r=QRect(QPoint(),self.image.size().scaled(self.size(),Qt.KeepAspectRatio))
            r.moveCenter(self.rect().center())
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(r,self.image)
        p.end()
    def closeEvent(self,e):
        self.display(None)
        e.accept()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.close()
        elif e.key()==Qt.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
