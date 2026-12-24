"""GUI-side capture controls. No screen grabbing, model loading or GPU sync here."""
import os
import time
import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QHBoxLayout, QPushButton, QSizePolicy
from rope.qt.bus import bus
from rope.qt.widgets.capture_viewfinder import CaptureViewfinder
from rope.qt.window_capture import WindowCapture


class LivePanel:
    def __init__(self, window):
        self.win = window
        self.active = False
        self.raw = None
        self.notice = ""
        self.notice_until = 0.
        window._capture_vf = window._capture_worker = None
        self.timer = QTimer(window)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.poll)
        bar = self.bar = QFrame()
        bar.setProperty("panelTier", "2")
        line = QHBoxLayout(bar)
        line.setContentsMargins(7, 4, 7, 4)
        self.status = QLabel()
        self.status.setStyleSheet("color:#89d6f8; font-size:12px")
        self.status.setMinimumWidth(110)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        line.addWidget(self.status, 1)
        self.pause_button = QPushButton("暂停捕获")
        self.pause_button.clicked.connect(self.pause_or_resume)
        self.lock_button = QPushButton("锁定蓝框")
        self.lock_button.setCheckable(True)
        self.lock_button.toggled.connect(self.lock)
        self.home_button = QPushButton("找回蓝框")
        self.home_button.clicked.connect(self.recenter)
        for btn in (self.pause_button, self.lock_button, self.home_button):
            btn.setCursor(Qt.PointingHandCursor)
            line.addWidget(btn)
        bar.setToolTip("拖动蓝框边缘移动，拖右下角调整大小。锁定后可直接操作框下的播放器。\n"
                       "空格暂停或继续。暂停时仍可找脸。切回视频模式即停止取景。")
        window._center_pane.layout().insertWidget(0, bar)
        bar.hide()

    @property
    def worker(self):
        return self.win._capture_worker

    def tell(self, text, duration=3.5):
        self.notice = text
        self.notice_until = time.monotonic() + duration
        self.status.setText(text)

    def switch(self, mode):
        w = self.win
        cp = w._center_pane
        vm = getattr(getattr(w, "_coordinator", None), "vm", None)
        if mode == "Capture" and getattr(cp, "loading_models", False):
            cp.preview_mode.set("Video", request_frame=False)
            w._tooltip_label.setText("正在预加载模型，加载完成后可打开屏幕捕获。")
            return
        if mode == "Capture" and (w._is_recording or getattr(vm, "record", False)):
            cp.preview_mode.set("Video", request_frame=False)
            w._tooltip_label.setText("请先结束视频录制，再切换到屏幕捕获。")
            return
        if mode == "Capture" and not self.active:
            if w._is_playing or getattr(vm, "play", False):
                bus.play_video.emit("stop_from_gui")
            w._is_playing = w._record_armed = False
            cp.set_play_state(False)
            cp.set_record_state(False)
            if vm is not None and hasattr(vm, "_scrub_cond"):
                with vm._scrub_cond:
                    vm._scrub_queue.clear()
        self.active = mode == "Capture"
        w._control["PreviewModeTextSel"] = mode
        bus.control_changed.emit(dict(w._control))
        self.bar.setVisible(self.active)
        cp.timeline.setEnabled(not self.active)
        cp.timeline.parentWidget().setVisible(not self.active)
        for key in ("TLRecButton", "TLBegButton", "TLLeftButton", "TLRightButton",
                    "TLPlayButton", "AddMarkerButton", "DelMarkerButton",
                    "PrevMarkerButton", "NextMarkerButton"):
            cp.buttons[key].setVisible(not self.active)
        for group in w._params_pane.model_controls:
            group.setEnabled(not self.active)
        for key in ("TLRecButton", "AudioButton", "PreloadModelsButton"):
            if key in cp.buttons:
                cp.buttons[key].setEnabled(not self.active)
        for key in ("BenchmarkButton", "BenchmarkHeadlessButton", "ClearVramButton"):
            if key in w._buttons:
                w._buttons[key].setEnabled(not self.active)
        if self.active:
            self.open()
            w._tooltip_label.setText("框住外部播放器，点「查找人脸」，选目标脸后再选左下方的素材脸。")
        else:
            self.exit()
            w._tooltip_label.setText("视频模式")

    def open(self):
        w = self.win
        if w._capture_vf is None:
            w._capture_vf = CaptureViewfinder(border_px=4, always_on_top=True)
            w._capture_vf.closed.connect(self.closed)
        vf = w._capture_vf
        vf.show()
        vf.raise_()
        vm = getattr(getattr(w, "_coordinator", None), "vm", None)
        if vm is not None:
            if self.worker is None:
                w._capture_worker = WindowCapture(vf, vm, lambda: dict(w._params_pane.values))
                self.worker.start()
            else:
                self.worker.resume()
            self.timer.start()
            self.pause_button.setText("暂停捕获")
            self.tell("拖蓝框边缘移动，右下角调大小", 2.5)
        return vf

    def exit(self, closing=False):
        self.timer.stop()
        self.raw = None
        self.active = False
        if self.worker:
            self.worker.pause(cancel=True)
            if closing:
                self.worker.stop()
                self.win._capture_worker = None
        if self.win._capture_vf is not None:
            self.win._capture_vf.hide()
        if not closing:
            self.win._refresh_current_frame()

    def closed(self):
        if self.worker:
            self.worker.stop()
            self.win._capture_worker = None
        self.win._capture_vf = None
        self.lock_button.setChecked(False)
        if self.active:
            self.win._center_pane.preview_mode.set("Video", request_frame=False)
            self.switch("Video")

    def recenter(self):
        vf = self.win._capture_vf
        if vf is None:
            vf = self.open()
        self.lock_button.setChecked(False)
        r = self.win.screen().availableGeometry()
        vf.resize(min(640, r.width()//2), min(480, r.height()//2))
        vf.move(r.center() - vf.rect().center())
        vf.show()
        vf.raise_()
        if self.worker and not self.worker.is_active():
            self.pause_or_resume()

    def lock(self, locked):
        vf = self.win._capture_vf
        if vf is not None:
            vf.set_locked(locked)
        self.lock_button.setText("解锁取景框" if locked else "锁定蓝框")

    def pause_or_resume(self):
        worker = self.worker
        if worker is None:
            return
        if worker.is_active():
            worker.pause()
            self.pause_button.setText("继续捕获")
        else:
            worker.resume()
            self.pause_button.setText("暂停捕获")
        self.notice_until = 0.

    def poll(self):
        worker = self.worker
        if not self.active or not worker:
            return
        frame = worker.poll()
        if frame is not None:
            self.raw, rgb = frame
            self.win._center_pane.preview.set_frame(rgb, False)
        action, seconds = worker.waiting()
        if seconds >= 1.2:
            msg = f"{action} · {int(seconds)} 秒"
            if seconds >= 3:
                msg += " · 请检查显卡负载"
            if self.status.text() != msg:
                self.status.setText(msg)
                self.status.setToolTip("首次加载可能较慢。若其他任务占用显存，可关闭「换脸」看原画，或减小蓝框再试。")
            return
        if time.monotonic() < self.notice_until:
            return
        if not worker.running:
            self.pause_button.setText("重试捕获")
        if worker.last_error:
            msg = worker.last_error
        elif not worker.is_active():
            msg = "已暂停，可查找人脸"
        else:
            width, height = worker.last_frame_size
            selected = sum(bool(f.get("SourceFaceAssignments")) for f in self.win._found_faces)
            mode = f"已指定 {selected} 人" if self.win._control.get("SwapFacesButton") else "原画"
            msg = f"{width} × {height}    {worker.measured_fps:.0f} 帧/秒    {mode}"
        if self.status.text() != msg:
            self.status.setText(msg)
            self.status.setToolTip(msg)

    def find(self):
        if self.raw is None or not self.worker:
            self.tell("请先把蓝框移到清晰的人脸画面")
            return
        raw = self.raw
        models = self.win._get_models()
        values = dict(self.win._params_pane.values)
        self.tell("正在查找人脸…", 45)
        def run():
            return analyze(models, values, raw)
        def done(faces, err):
            if err:
                self.tell("查找失败，请重试")
            else:
                self.win._accept_detections(faces)
                self.tell(f"检测到 {len(faces)} 张脸，列表共 {len(self.win._found_faces)} 个目标" if faces
                          else "没有检测到人脸，请调整取景范围")
        self.worker.request("find", run, done)

    def sources(self, paths):
        w = self.win
        if not self.worker:
            return
        idx = w._center_pane.found_faces_gallery.selected_index()
        paths = list(paths)
        if not paths or not 0 <= idx < len(w._found_faces):
            if paths:
                self.tell("请先查找人脸并点击要替换的目标")
            return
        models, values = w._get_models(), dict(w._params_pane.values)
        missing = [p for p in paths if p not in w._source_face_embeddings]
        target = w._found_faces[idx]
        self.tell("正在识别素材脸…", 45)
        def run():
            results = {}
            for path in missing:
                try:
                    bgr = cv2.imdecode(np.fromfile(os.fspath(path), dtype=np.uint8), cv2.IMREAD_COLOR)
                    if bgr is not None:
                        det = analyze(models, values, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), max_num=1)
                        if det:
                            results[path] = det[0][0]
                except Exception as e:
                    print("[capture] source failed:", e)
            return results
        def done(results, err):
            if err or not any(p in (results or {}) or p in w._source_face_embeddings for p in paths):
                self.tell("素材脸识别失败，请用清晰的完整头像")
                return
            if not any(f is target for f in w._found_faces):
                return
            w._source_face_embeddings.update(results)
            if results:
                w._update_session_mean_embedding()
            # Bind to the slot clicked at request time, even if the user
            # selects a second face before the first lookup finishes.
            w._apply_sources(paths, idx)
            self.worker.invalidate()
            self.tell(f"已为第 {idx + 1} 张脸指定素材" +
                      ("" if w._control.get("SwapFacesButton") else "，点「换脸」开始"))
        self.worker.request(("source", idx), run, done)


def analyze(models, values, rgb, max_num=20):
    """No widget or Qt access. Bad landmarks on one face cannot discard the rest."""
    import torch
    chw = torch.from_numpy(np.ascontiguousarray(rgb, dtype=np.uint8)).to("cuda").permute(2,0,1)
    kpss = models.run_detect(chw, str(values.get("DetectTypeTextSel", "Retinaface")),
                             max_num=max_num, score=float(values.get("DetectScoreSlider",50))/100.,
                             input_size=int(values.get("DetectInputSizeTextSel",640)))
    out = []
    for kps in kpss:
        if not np.isfinite(kps).all():
            continue
        try:
            emb, crop = models.run_recognize(chw, kps)
            emb = np.asarray(emb, dtype=np.float32).reshape(-1).copy()
            if np.isfinite(emb).all() and np.linalg.norm(emb)>0:
                out.append((emb,crop.detach().cpu().numpy().astype(np.uint8)))
        except Exception as e:
            print("[capture] skipped face:", e)
    return out
