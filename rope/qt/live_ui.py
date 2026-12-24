"""GUI-side capture controls. No screen grabbing, model loading or GPU sync here."""
import os
import time
import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QHBoxLayout, QPushButton, QSizePolicy
from rope.qt.bus import bus
from rope.yadi.detection import detection_message
from rope.yadi.all_faces import AllFaces
from rope.qt.widgets.capture_viewfinder import CaptureViewfinder
from rope.qt.window_capture import WindowCapture
from rope.qt.yadi_studio import RegionOverlay, Monitor, button
from PySide6.QtWidgets import QApplication


class LivePanel:
    def __init__(self, window):
        self.win = window
        self.active = False
        self.raw = None
        self.target = None
        self.overlays = []
        self.monitor = None
        self._result = None
        self.comparing = False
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
        self.status.setTextFormat(Qt.PlainText)
        window._center_pane.toggle_row.layout().insertWidget(0, self.status, 8)
        self.status.hide()
        self.pause_button = QPushButton("暂停捕获")
        self.pause_button.clicked.connect(self.pause_or_resume)
        self.lock_button = QPushButton("锁定蓝框")
        self.lock_button.setCheckable(True)
        self.lock_button.toggled.connect(self.lock)
        self.home_button = QPushButton("居中")
        self.home_button.setToolTip("将取景框找回到主窗口所在屏幕")
        self.home_button.clicked.connect(self.recenter)
        self.draw_button = button("框选", "plain", "拖动鼠标选择新的区域", self.draw)
        self.monitor_button = button("独立预览", "plain", "独立输出窗口。F11 切换全屏，Esc 关闭", self.popout)
        self.compare_button = QPushButton("按住对比")
        self.compare_button.setToolTip("按住查看同一帧原画，松开恢复。")
        self.compare_button.pressed.connect(lambda:self.compare(True))
        self.compare_button.released.connect(lambda:self.compare(False))
        for btn in (self.pause_button, self.draw_button, self.lock_button, self.home_button,
                    self.compare_button, self.monitor_button):
            if btn is self.compare_button:
                line.addStretch(1)
            btn.setCursor(Qt.PointingHandCursor)
            line.addWidget(btn)
        bar.setToolTip("拖动蓝框边缘移动，拖右下角调整大小。锁定后可直接操作框下的播放器。\n"
                       "空格暂停或继续。暂停时仍可找脸。切回视频模式即停止取景。")
        window._center_pane.layout().insertWidget(0, bar)
        bar.hide()
        self.all_button = window._center_pane.buttons["AllFacesButton"]
        self.all_button.toggled.connect(self.toggle_all)
        self._prior_swap = False
        self.auto = None

    @property
    def worker(self):
        return self.win._capture_worker

    def tell(self, text, duration=3.5):
        self.notice = text
        self.notice_until = time.monotonic() + duration
        self.status.setText(text)
        self.status.setToolTip(text)

    def _put_auto(self, source):
        self.auto = source
        vm = getattr(getattr(self.win, "_coordinator", None), "vm", None)
        if vm is not None:
            vm.yadi_auto = source
        if self.worker:
            self.worker.cancel_jobs()
            self.worker.invalidate()
        if source is not None and source.source is None:
            self.win._center_pane.auto_hint.setText("点左侧素材脸或下方人脸特征。新人入镜也会自动处理。")
            self.win._apply_assigned_highlight([])

    def toggle_all(self, on):
        w = self.win
        cp = w._center_pane
        if on and not self.active:
            self.all_button.setChecked(False)
            return
        cp.auto_hint.setVisible(on)
        cp.found_faces_gallery.setVisible(not on)
        cp.buttons["FindFacesButton"].setVisible(not on)
        cp.buttons["ClearFacesButton"].setText("退出并清空" if on else "清空目标")
        cp.target_title.setText("全部人脸 · 共用素材" if on else "目标人脸")
        idx = cp.found_faces_gallery.selected_index()
        slot = w._found_faces[idx] if 0 <= idx < len(w._found_faces) else None
        if on:
            self._prior_swap = bool(w._control.get("SwapFacesButton"))
            self._put_auto(AllFaces())
            if not self._prior_swap:
                w._on_toggle_swap_faces()
            chosen = [it.data(Qt.UserRole) for it in w._faces_panel.list.selectedItems()
                      if it.data(Qt.UserRole)]
            if chosen:
                self.sources(chosen)
            elif w._active_merged_embedding is not None:
                name, vector = w._active_merged_embedding
                self.bind_all(vector, ["emb:" + name])
            elif slot and slot.get("AssignedEmbedding") is not None:
                self.bind_all(slot["AssignedEmbedding"], slot.get("SourceFaceAssignments", ()))
            else:
                self.tell("全部人脸已开启，请选素材脸")
            w._tooltip_label.setText("全部人脸 · 点击素材脸即可应用到所有新入镜的人。关闭此模式可恢复手动配对。")
            return
        if self.auto is None:
            return
        if not self._prior_swap and w._control.get("SwapFacesButton"):
            w._on_toggle_swap_faces()
        self._put_auto(None)
        tags = (slot or {}).get("SourceFaceAssignments", ())
        w._selected_source_paths = [t for t in tags if not t.startswith("emb:")]
        w._active_merged_embedding = None
        w._faces_panel.set_selected_paths(w._selected_source_paths)
        w._apply_assigned_highlight(tags)
        self.tell("已恢复手动配对")
        w._tooltip_label.setText("手动配对 · 查找人脸 → 选目标 → 点素材脸 → 开启换脸")

    def bind_all(self, vector, tags):
        if self.auto is None:
            return
        try:
            source = AllFaces(vector, tags)
        except ValueError as exc:
            self._put_auto(AllFaces())
            self.tell(str(exc))
            return
        self._put_auto(source)
        w = self.win
        w._apply_assigned_highlight(tags)
        label = " + ".join(os.path.basename(s.removeprefix("emb:")) for s in tags)
        if len(label) > 42:
            label = label[:41] + "…"
        w._center_pane.auto_hint.setText(f"当前素材  {label}    ·    画面中所有人使用同一素材，关闭「全部人脸」可恢复手动配对。")
        self.tell("全部人脸 · 素材已就绪" if w._control.get("SwapFacesButton") else "素材已就绪，请打开「换脸」")

    def select(self, target):
        w = self.win
        if self.active and self.target == target:
            if target is None:
                self.draw()
            return
        self.target = target
        w._center_pane.preview_mode.set("Capture", request_frame=False)
        self.switch("Capture")

    def draw(self):
        if self.overlays or not self.active or self.target:
            return
        self.resume_draw = bool(self.worker and self.worker.is_active())
        if self.worker:
            self.worker.pause()
        self.win._capture_vf.hide()
        self.overlays = [RegionOverlay(s,self.finish_draw) for s in QApplication.screens()]
        for overlay in self.overlays:
            overlay.show()
        if self.overlays:
            self.overlays[0].activateWindow()

    def finish_draw(self, rect):
        if not self.overlays:
            return
        old, self.overlays = self.overlays, []
        for o in old:
            o.hide()
            o.deleteLater()
        if not self.active or not self.win._capture_vf:
            return
        vf = self.win._capture_vf
        if rect is not None:
            self.lock_button.setChecked(False)
            vf.setGeometry(rect.adjusted(-4,-4,4,4))
        vf.show()
        if self.worker and (self.resume_draw or rect is not None):
            self.worker.resume()
            self.pause_button.setText("暂停捕获")
        self.notice_until = 0

    def popout(self):
        if self.monitor is None:
            self.monitor = Monitor()
        self.monitor.display(self._result)
        self.monitor.show()
        self.monitor.raise_()
        self.tell("独立预览已打开，请放在选区外")

    def current_frame(self):
        if not self.active or not self.worker or self.worker.source_error:
            return None
        return self.raw if self.comparing else self._result

    def compare(self, raw):
        self.comparing = raw
        if self.raw is not None:
            self.win._center_pane.preview.set_frame(self.raw if raw else self._result,False)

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
        if self.active and mode != "Capture":
            # A local refresh may be synchronous. Remove all live targets first.
            w._on_clear_faces(refresh=False)
        changed = not self.active or (self.worker and self.worker.target != self.target)
        self.active = mode == "Capture"
        if not self.active:
            self.target = None
        w._control["PreviewModeTextSel"] = mode
        bus.control_changed.emit(dict(w._control))
        self.bar.setVisible(self.active)
        self.all_button.setVisible(self.active)
        self.status.setVisible(self.active)
        cp.buttons["AudioButton"].setVisible(not self.active)
        cp.buttons["PreloadModelsButton"].setVisible(not self.active)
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
            w._local_ready = False
            cp.canvas.setCurrentWidget(cp.preview)
            if changed:
                self.raw = self._result = None
                if self.monitor:
                    self.monitor.display(None)
                if self.worker:
                    self.worker.pause(cancel=True)
                w._on_clear_faces()
                w._center_pane.preview.set_frame(np.zeros((16,16,3),np.uint8),False)
            self.open()
            label = self.target.title[:30] if self.target else "区域捕获"
            w._tooltip_label.setText(label+"   ·   点「全部人脸」后选素材，或「查找人脸」后逐人配对")
        else:
            self.exit()
            w._tooltip_label.setText("本地媒体  ·  在左侧选择图片或视频")
        if hasattr(w,"studio"):
            w.studio.refresh()

    def open(self):
        w = self.win
        if w._capture_vf is None:
            w._capture_vf = CaptureViewfinder(border_px=4, always_on_top=True)
            w._capture_vf.closed.connect(self.closed)
        vf = w._capture_vf
        for btn in (self.lock_button,self.home_button,self.draw_button):
            btn.setVisible(self.target is None)
        if self.target is None:
            vf.show()
            vf.raise_()
        else:
            vf.hide()
        vm = getattr(getattr(w, "_coordinator", None), "vm", None)
        if vm is not None:
            if self.worker is None:
                w._capture_worker = WindowCapture(vf, vm, lambda: dict(w._params_pane.values))
            self.worker.set_target(self.target)
            self.worker.resume()
            self.timer.start()
            self.pause_button.setText("暂停捕获")
            self.tell(("正在读取  "+self.target.title) if self.target else "拖蓝框边缘移动，右下角调大小", 2.5)
        return vf

    def exit(self, closing=False):
        self.timer.stop()
        self.raw = self._result = None
        self.comparing = False
        self.active = False
        self.finish_draw(None)
        if self.monitor:
            self.monitor.close()
        if self.worker:
            self.worker.pause(cancel=True)
            if closing:
                self.worker.stop()
                self.win._capture_worker = None
        if self.win._capture_vf is not None:
            self.win._capture_vf.hide()
        if not closing:
            if getattr(self.win,"_current_media_path",None):
                self.win._refresh_current_frame()
            else:
                self.win.show_splash()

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
            self._result = rgb
            if not self.comparing:
                self.win._center_pane.preview.set_frame(rgb, False)
            if self.monitor is not None and self.monitor.isVisible():
                self.monitor.display(rgb)
        if worker.source_error and worker.is_active():
            if self.raw is not None:
                self.raw = self._result = None
                self.win._center_pane.preview.set_frame(np.zeros((16,16,3),np.uint8), False)
                if self.monitor:
                    self.monitor.display(None)
            self.status.setText(worker.source_error)
            self.status.setToolTip(worker.source_error)
            self.notice_until = 0.
            return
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
            if self.auto is not None and self.win._control.get("SwapFacesButton"):
                mode = f"全部 · {self.auto.count} 人" if self.auto.source is not None else "待选素材脸"
            msg = f"{width}×{height}   {worker.measured_fps:.0f} FPS   {worker.latency_ms:.0f} ms   {mode}"
        if self.status.text() != msg:
            self.status.setText(msg)
            self.status.setToolTip(msg+f"\n处理耗时含取景与排队，繁忙时已跳过 {worker.dropped} 帧")

    def detection_error(self, error):
        message = detection_message(error)
        self.tell(message, 8)
        self.status.setToolTip(f"{message}\n{str(error)[:480]}")
        self.win._tooltip_label.setText(message)

    def find(self):
        if self.auto is not None:
            self.tell("全部人脸模式只需选择素材脸")
            return
        if self.raw is None or not self.worker or self.worker.source_error:
            self.tell("请先恢复窗口并等待清晰画面" if self.target else "请先把蓝框移到清晰的人脸画面")
            return
        raw = self.raw
        models = self.win._get_models()
        values = dict(self.win._params_pane.values)
        self.tell("正在查找人脸…", 45)
        def run():
            return analyze(models, values, raw)
        def done(faces, err):
            if err:
                self.detection_error(err)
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
        automatic = self.auto is not None
        if automatic:
            self._put_auto(AllFaces())
            w._selected_source_paths = []
            if not paths:
                self.tell("请重新选择素材脸")
                return
        elif not paths or not 0 <= idx < len(w._found_faces):
            if paths:
                self.tell("点「全部人脸」自动处理，或先查找目标脸")
            return
        models, values = w._get_models(), dict(w._params_pane.values)
        missing = [p for p in paths if p not in w._source_face_embeddings]
        target = self.auto if automatic else w._found_faces[idx]
        if not missing:
            w._apply_sources(paths, None if automatic else idx)
            self.worker.invalidate()
            return
        self.tell("正在识别素材脸…", 45)
        def run():
            results = {}
            failure = None
            for path in missing:
                try:
                    bgr = cv2.imdecode(np.fromfile(os.fspath(path), dtype=np.uint8), cv2.IMREAD_COLOR)
                    if bgr is not None:
                        det = analyze(models, values, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), max_num=1)
                        if det:
                            results[path] = det[0][0]
                except Exception as e:
                    failure = e
                    print("[capture] source failed:", e)
            if failure is not None and not results and len(missing) == len(paths):
                raise failure
            return results
        def done(results, err):
            if err:
                self.detection_error(err)
                return
            if not any(p in (results or {}) or p in w._source_face_embeddings for p in paths):
                self.tell("素材脸识别失败，请用清晰的完整头像")
                return
            if automatic and target is not self.auto:
                return
            if not automatic and not any(f is target for f in w._found_faces):
                return
            w._source_face_embeddings.update(results)
            if results:
                w._update_session_mean_embedding()
            if automatic:
                w._apply_sources(paths)
                return
            # Bind to the slot clicked at request time, even if the user
            # selects a second face before the first lookup finishes.
            w._apply_sources(paths, idx)
            self.worker.invalidate()
            self.tell(f"已为第 {idx + 1} 张脸指定素材" +
                      ("" if w._control.get("SwapFacesButton") else "，点「换脸」开始"))
        self.worker.request(("source", "all" if automatic else idx), run, done)


def analyze(models, values, rgb, max_num=20):
    """No widget or Qt access. Bad landmarks on one face cannot discard the rest."""
    import torch
    chw = torch.from_numpy(np.ascontiguousarray(rgb, dtype=np.uint8)).to("cuda").permute(2,0,1)
    kpss = models.run_detect(chw, str(values.get("DetectTypeTextSel", "Retinaface")),
                             max_num=max_num, score=float(values.get("DetectScoreSlider",50))/100.,
                             input_size=int(values.get("DetectInputSizeTextSel",640)))
    out = []
    failure = None
    for kps in kpss:
        if not np.isfinite(kps).all():
            continue
        try:
            emb, crop = models.run_recognize(chw, kps)
            emb = np.asarray(emb, dtype=np.float32).reshape(-1).copy()
            if np.isfinite(emb).all() and np.linalg.norm(emb)>0:
                out.append((emb,crop.detach().cpu().numpy().astype(np.uint8)))
        except Exception as e:
            failure = e
            print("[detection] skipped face:", e)
    if failure is not None and not out:
        raise failure
    return out
