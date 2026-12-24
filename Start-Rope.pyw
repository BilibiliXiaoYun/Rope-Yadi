"""Local launcher. Only isolate paths, label the window and capture errors."""
import ctypes
import datetime
import os
from pathlib import Path
import sys
import traceback

root = Path(__file__).resolve().parent
os.chdir(root)
log = root / "logs" / f"run-{datetime.datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}.log"

def launch():
    log.parent.mkdir(exist_ok=True)
    sys.stdout = sys.stderr = log.open("a", encoding="utf-8", buffering=1)
    print("Rope Yadi", datetime.datetime.now(), sys.executable)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Rope.Yadi.Desktop")
    (root / "Output").mkdir(exist_ok=True)
    for name, value in (("TEMP", "temp"), ("TMP", "temp"), ("CUDA_CACHE_PATH", "cuda")):
        folder = root / "runtime" / value
        folder.mkdir(parents=True, exist_ok=True)
        os.environ[name] = str(folder)
    os.environ["PATH"] = os.pathsep.join((
        str(Path(sys.executable).parent),
        str(Path(sys.prefix) / "Lib" / "site-packages" / "torch" / "lib"),
        str(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WinGet" / "Links"),
        os.environ["PATH"],
    ))
    os.environ["PYTHONUTF8"] = "1"
    sys.dont_write_bytecode = True
    import rope
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication, QLabel, QMainWindow
    qt = QApplication([str(root / "Rope.py")])
    from PySide6.QtGui import QIcon
    qt.setApplicationName("Rope Yadi")
    qt.setWindowIcon(QIcon(str(root / "rope" / "media" / "yadi.ico")))
    splash = QLabel("Rope Yadi     ·     正在加载视频与显卡组件…")
    splash.setWindowFlags(Qt.WindowType.SplashScreen)
    splash.setAlignment(Qt.AlignmentFlag.AlignCenter)
    splash.setStyleSheet("background:#191927;color:#d6d4ff;font:15px 'Microsoft YaHei UI';padding:28px;border:1px solid #6963a0")
    splash.adjustSize()
    screen = qt.primaryScreen().availableGeometry()
    splash.move(screen.center() - splash.rect().center())
    splash.show()
    qt.processEvents()
    from rope.qt import app

    def ready():
        for w in qt.topLevelWidgets():
            if isinstance(w, QMainWindow) and w.isVisible():
                w.setWindowTitle("Rope Yadi  ·  0.1")
                print("READY", datetime.datetime.now(), w.geometry())
                splash.close()
                return
        QTimer.singleShot(120, ready)
    QTimer.singleShot(0, ready)
    return app.run()

if __name__ == "__main__":
    try:
        result = launch()
    except Exception:
        detail = traceback.format_exc()
        if sys.stderr:
            print(detail, file=sys.stderr, flush=True)
        ctypes.windll.user32.MessageBoxW(0, f"Rope Yadi 启动失败。\n\n{detail[-820:]}\n\n启动日志\n{log}", "Rope Yadi", 0x10)
        result = 1
    sys.exit(result)
