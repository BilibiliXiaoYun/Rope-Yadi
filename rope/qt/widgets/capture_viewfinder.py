"""Frameless click-through capture viewfinder.

Qt replacement for rope/modules/CaptureViewfinder.py (Tk Toplevel with a
magenta chromakey). The Qt version is structurally cleaner:

- A frameless top-level QWidget with WA_TranslucentBackground. The whole
  window is genuinely transparent; we only paint the colored border in
  paintEvent. No chromakey color needed.

- Click-through is opt-in via a "Lock" toggle. When locked we set the
  WindowTransparentForInput flag, which makes mouse clicks fall through
  the entire window to whatever's underneath. While unlocked the user can
  drag and resize the viewfinder normally.

- get_capture_bbox() returns the screen-coord rect of the transparent
  inner area (the captured region), in the mss-style dict the existing
  capture backends (dxcam/bettercam/mss) consume unchanged.

The Tk version's WindowCapture worker (capture thread + swap thread) is
backend-agnostic and Tk-free below the viewfinder level — Phase E reuses
WindowCapture verbatim, only swapping the viewfinder factory.
"""

from __future__ import annotations

from typing import Optional
import sys
import math
from PySide6.QtCore import QTimer

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    _user = ctypes.WinDLL("user32", use_last_error=True)
    _user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]


def pixel_bbox(x, y, width, height, border, scale):
    """Client coordinates are native pixels. Only the Qt border needs scaling."""
    inset = max(1, math.floor(border * scale + .5))
    return dict(left=x + inset, top=y + inset,
                width=max(0, width - 2 * inset), height=max(0, height - 2 * inset))

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


DEFAULT_BORDER_PX = 4
BORDER_COLOR = QColor("#0066FF")


class CaptureViewfinder(QWidget):
    """Frameless, transparent-center widget defining a screen-capture region.

    Public signals:
        closed     — user closed the window
        bbox_changed(left, top, w, h) — geometry changed (drag/resize)
    """

    closed = Signal()
    bbox_changed = Signal(int, int, int, int)

    def __init__(
        self,
        *,
        border_px: int = DEFAULT_BORDER_PX,
        always_on_top: bool = True,
        parent: QWidget | None = None,
    ):
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        if always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        super().__init__(parent, flags)

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Rope 屏幕取景框")

        self._border_px = max(1, int(border_px))
        self._locked = False
        self._bbox_snapshot = None
        self._bbox_clock = QTimer(self)
        self._bbox_clock.setInterval(75)
        self._bbox_clock.timeout.connect(self._snapshot_geometry)

        # Drag/resize state
        self._drag_origin: Optional[QPoint] = None
        self._resize_corner: Optional[str] = None  # "br" only for now
        self._drag_initial_geom: Optional[QRect] = None

        self.setMinimumSize(80, 80)
        self.setGeometry(200, 200, 640, 480)
        self.setMouseTracking(True)

    # ----- Public API --------------------------------------------------------

    def get_capture_bbox(self) -> dict | None:
        # Only ever read an immutable-by-convention snapshot on capture-grab.
        # QWidget and screen APIs must stay on the GUI thread.
        box = self._bbox_snapshot
        return dict(box) if box else None

    def _snapshot_geometry(self):
        if not self.isVisible() or self.isMinimized():
            self._bbox_snapshot = None
            return
        scale = self.devicePixelRatioF()
        if sys.platform == 'win32':
            # Qt 6 is per-monitor DPI aware. Physical virtual desktop origins
            # can be negative and must not be multiplied by the DPR again.
            hwnd = int(self.winId())
            r, p = wintypes.RECT(), wintypes.POINT()
            if not (_user.GetClientRect(hwnd, ctypes.byref(r)) and
                    _user.ClientToScreen(hwnd, ctypes.byref(p))):
                self._bbox_snapshot = None
                return
            x, y, w, h = p.x, p.y, r.right - r.left, r.bottom - r.top
            if w and self.width():
                scale = w / self.width()
        else:
            g, origin = self.geometry(), self.screen().geometry().topLeft()
            x = origin.x() + round((g.x() - origin.x()) * scale)
            y = origin.y() + round((g.y() - origin.y()) * scale)
            w, h = round(g.width() * scale), round(g.height() * scale)
        self._bbox_snapshot = pixel_bbox(x, y, w, h, self._border_px, scale)

    def showEvent(self, e):
        super().showEvent(e)
        if sys.platform == "win32":
            # Windows 11 may blend the four DWM corners into a narrow ROI.
            # DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_DONOTROUND.
            pref = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(int(self.winId())), 33, ctypes.byref(pref), 4)
        self._snapshot_geometry()
        QTimer.singleShot(0, self.update)
        self._bbox_clock.start()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._snapshot_geometry()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._snapshot_geometry()

    def hideEvent(self, e):
        self._bbox_clock.stop()
        self._bbox_snapshot = None
        super().hideEvent(e)

    def set_border_px(self, n: int) -> None:
        self._border_px = max(1, int(n))
        self._snapshot_geometry()
        self.update()

    def set_always_on_top(self, on: bool) -> None:
        visible = self.isVisible()
        if on:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        else:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
        # Re-show is required for the flag change to take effect on Windows.
        if visible:
            self.show()

    def set_locked(self, locked: bool) -> None:
        """When locked: window becomes click-through and refuses drag/resize.

        On Windows this maps to the WindowTransparentForInput flag, which
        causes mouse events to pass straight through to whatever app sits
        underneath — exactly what's needed when capturing live UI.
        """
        self._locked = bool(locked)
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowTransparentForInput, self._locked)
        if visible:
            self.show()
        self.update()

    # ----- Painting ----------------------------------------------------------

    def paintEvent(self, _e):
        self._snapshot_geometry()
        p = QPainter(self)
        scale = self.devicePixelRatioF()
        w, h = round(self.width()*scale), round(self.height()*scale)
        box = self._bbox_snapshot
        b = max(1, math.floor(self._border_px * scale + .5))
        if box:
            w, h = box["width"] + 2*b, box["height"] + 2*b
        p.scale(1 / scale, 1 / scale)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(0, 0, w, h, Qt.transparent)
        color = QColor("#FF6600") if self._locked else BORDER_COLOR
        for edge in ((0, 0, w, b), (0, h-b, w, b), (0, b, b, h-2*b), (w-b, b, b, h-2*b)):
            p.fillRect(*edge, color)
        if not self._locked:
            n = round(20 * scale)
            p.fillRect(w-n, h-b, n, b, QColor("#7cdbff"))
            p.fillRect(w-b, h-n, b, n, QColor("#7cdbff"))
        p.end()

    # ----- Drag / resize -----------------------------------------------------

    def _hit_resize_corner(self, pos: QPoint) -> bool:
        # Bottom-right 14px square = resize handle
        corner = 14
        return (
            pos.x() >= self.width() - corner
            and pos.y() >= self.height() - corner
        )

    def mousePressEvent(self, e):
        if self._locked or e.button() != Qt.LeftButton:
            return
        if self._hit_resize_corner(e.position().toPoint()):
            self._resize_corner = "br"
        else:
            self._resize_corner = None
        self._drag_origin = e.globalPosition().toPoint()
        self._drag_initial_geom = self.geometry()

    def mouseMoveEvent(self, e):
        if self._locked or self._drag_origin is None:
            return
        gpos = e.globalPosition().toPoint()
        dx = gpos.x() - self._drag_origin.x()
        dy = gpos.y() - self._drag_origin.y()
        g0 = self._drag_initial_geom
        if self._resize_corner == "br":
            new_w = max(self.minimumWidth(), g0.width() + dx)
            new_h = max(self.minimumHeight(), g0.height() + dy)
            self.setGeometry(g0.x(), g0.y(), new_w, new_h)
        else:
            self.setGeometry(g0.x() + dx, g0.y() + dy, g0.width(), g0.height())
        g = self.geometry()
        self.bbox_changed.emit(g.x(), g.y(), g.width(), g.height())

    def mouseReleaseEvent(self, _e):
        self._drag_origin = None
        self._resize_corner = None
        self._drag_initial_geom = None

    # ----- Close handling ----------------------------------------------------

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)
