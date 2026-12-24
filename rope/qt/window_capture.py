"""Physical screen grabber with one in-flight job and latest-frame delivery."""
from __future__ import annotations

import threading
import time
from typing import Optional

import numpy as np


class _MssBackend:
    def __init__(self):
        import mss
        self.sct = mss.mss()

    def grab(self, bbox):
        raw = np.asarray(self.sct.grab(bbox))
        # BGRA -> RGB via reversed slice (faster than cv2.cvtColor).
        return np.ascontiguousarray(raw[..., 2::-1])

    def close(self):
        try:
            self.sct.close()
        except Exception:
            pass


class _DxcamBackend:
    """DXGI capture via bettercam (preferred) or dxcam (fallback)."""

    def __init__(self):
        try:
            import bettercam as _dxcam
            self._impl_name = "bettercam"
        except ImportError:
            import dxcam as _dxcam
            self._impl_name = "dxcam"
            print("[WindowCapture] WARNING: using legacy dxcam -- its "
                  "native color-conversion kernel has known GIL bugs. "
                  "Recommended: pip uninstall dxcam && pip install bettercam")
        cam = _dxcam.create(output_color="RGB")
        if cam is None:
            raise RuntimeError(f"{self._impl_name}.create() returned None")
        self.cam = cam
        self.rect = self._probe_rect(cam)
        try:
            cam.grab()  # warm-up to skip the first-grab stall
        except Exception:
            pass

    @staticmethod
    def _probe_rect(cam):
        for getter in (
            lambda c: (int(c.output.position[0]), int(c.output.position[1]),
                       int(c.output.position[0]) + int(c.output.resolution[0]),
                       int(c.output.position[1]) + int(c.output.resolution[1])),
            lambda c: (int(c.region[0]), int(c.region[1]),
                       int(c.region[2]), int(c.region[3])),
        ):
            try:
                return getter(cam)
            except Exception:
                continue
        return None

    def can_grab(self, bbox):
        if self.rect is None:
            return False
        bx1 = bbox["left"]; by1 = bbox["top"]
        bx2 = bx1 + bbox["width"]; by2 = by1 + bbox["height"]
        ox1, oy1, ox2, oy2 = self.rect
        return bx1 >= ox1 and by1 >= oy1 and bx2 <= ox2 and by2 <= oy2

    def grab(self, bbox):
        bx1 = bbox["left"]; by1 = bbox["top"]
        bx2 = bx1 + bbox["width"]; by2 = by1 + bbox["height"]
        ox, oy = self.rect[:2]
        return self.cam.grab(region=(bx1-ox, by1-oy, bx2-ox, by2-oy))

    def close(self):
        try:
            self.cam.release()
        except Exception:
            pass


class WindowCapture:
    """One grabber, one inference at a time, one pending and one ready frame.

    All Qt reads and writes happen on the GUI thread. The grabber only reads
    the viewfinder's physical-coordinate snapshot. A single inference slot
    keeps shared TensorRT sessions and per-face buffers from overlapping.
    """

    def __init__(self, viewfinder, vm, get_parameters):
        self.viewfinder, self.vm = viewfinder, vm
        params = get_parameters() or {}
        self._threads = max(1, int(params.get("ThreadsSlider", 1)))
        self.target_fps = max(1., min(60., float(params.get("CaptureFPSSlider", 30))))
        self.measured_fps = 0.
        self.last_frame_size = (0, 0)
        self.running = self._active = False
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._capture_thread = None
        self._epoch = 0
        self._pending = self._ready = self._inflight = None
        self._jobs = {}
        self._results = {}
        self._tickets = {}
        self._fps_count = 0
        self._fps_t0 = 0.
        self._last_err_log_t = 0.
        self.last_error = ""
        self.failures = 0
        self._retry_after = 0.
        self._region = None
        self._busy_since = 0.
        self.target = None
        self.source_error = ""
        self.latency_ms = 0.
        self._started_at = 0.
        self.dropped = 0
        self._generation = 0

    def set_target(self, target):
        with self._lock:
            self._epoch += 1
            self._generation += 1
            self.target = target
            self._pending = self._ready = self._region = None
            self.last_error = self.source_error = ""
            self._jobs.clear()
            self._tickets.clear()
            self._results.clear()
            self.dropped = 0
            self.vm.yadi_epoch = self._epoch
        self._wake.set()

    def waiting(self):
        with self._lock:
            if self._inflight is None:
                return "", 0.
            key, data = self._inflight
            if key is None:
                if data[0] != self._epoch or not self._active:
                    return "", 0.
                action = "正在处理画面"
            else:
                if self._tickets.get(key) is not data[0]:
                    return "", 0.
                action = "正在查找人脸" if key == "find" else "正在识别素材"
            return action, time.monotonic() - self._busy_since

    def _needs_swap(self):
        ctrl = getattr(self.vm, "control", None)
        if not isinstance(ctrl, dict) or not ctrl.get("SwapFacesButton"):
            return False
        from rope.yadi.all_faces import live_source
        auto = live_source(self.vm, ctrl)
        if auto is not None:
            return auto.source is not None
        return any(f.get("SourceFaceAssignments") and f.get("AssignedEmbedding") is not None
                   for f in (getattr(self.vm, "found_faces", None) or ()))

    def _sync_pool(self):
        if getattr(self.vm, "_executor", None) is None:
            self.vm._ensure_executor(self._threads)

    def start(self):
        if self.running:
            return
        self._sync_pool()
        self._stop.clear()
        self.running = True
        self._active = True
        self._fps_t0 = time.monotonic()
        self._capture_thread = threading.Thread(
            target=self._capture_worker, name="capture-grab", daemon=True)
        self._capture_thread.start()

    def stop(self):
        self.pause(cancel=True)
        self.running = False
        self._stop.set()
        self._wake.set()
        if self._capture_thread:
            self._capture_thread.join(timeout=1.)
        self._capture_thread = None

    def invalidate(self):
        with self._lock:
            self._epoch += 1
            self.vm.yadi_epoch = self._epoch
            self._pending = self._ready = None
            self._retry_after = 0.
            self.last_error = ""

    def pause(self, *, cancel=False):
        with self._lock:
            self._active = False
            self._epoch += 1
            self._generation += 1
            self.vm.yadi_epoch = self._epoch
            self._pending = self._ready = None
            if cancel:
                self._jobs.clear()
                self._results.clear()
                self._tickets.clear()

    def resume(self):
        if not self.running:
            self.start()
            return
        self._sync_pool()
        with self._lock:
            self._active = True
            self._fps_t0 = time.monotonic()
            self._fps_count = 0
            self.last_error = ""
        self._wake.set()

    def is_running(self):
        return self.running

    def is_active(self):
        return self.running and self._active

    def request(self, key, task, callback):
        """Coalesce requests of the same kind. Callback runs in poll(), on Qt."""
        ticket = object()
        with self._lock:
            self._tickets[key] = ticket
            self._results.pop(key, None)
            self._jobs[key] = (ticket, task, callback)
        self._wake.set()

    def cancel_jobs(self):
        with self._lock:
            self._jobs.clear()
            self._results.clear()
            self._tickets.clear()

    def poll(self):
        with self._lock:
            jobs = self._results
            self._results = {}
        for key, (ticket, callback, value, error) in jobs.items():
            if self._tickets.get(key) is ticket:
                self._tickets.pop(key, None)
                callback(value, error)
        with self._lock:
            frame, self._ready = self._ready, None
        return frame

    def _make_backends(self):
        dx = fallback = None
        try:
            dx = _DxcamBackend()
        except ImportError:
            pass
        except Exception as e:
            print("[WindowCapture] DXGI init:", e)
        try:
            fallback = _MssBackend()
        except Exception as e:
            print("[WindowCapture] MSS init:", e)
        return dx, fallback

    def _problem(self, message, exc):
        now = time.monotonic()
        self.last_error = message
        if now - self._last_err_log_t > 4:
            self._last_err_log_t = now
            print(f"[WindowCapture] {message} {type(exc).__name__}: {exc}", flush=True)

    def _capture_worker(self):
        from rope.yadi.windows import WindowFeed
        feed = None
        generation = -1
        dx, fallback = self._make_backends()
        try:
            while not self._stop.is_set():
                self._wake.clear()
                self._pump()
                with self._lock:
                    target, version, active = self.target, self._generation, self._active
                if version != generation:
                    if feed:
                        feed.close()
                    generation = version
                    feed = WindowFeed(target) if active and target else None
                if not active:
                    self._wake.wait(0.1)
                    continue
                t0 = time.monotonic()
                rgb = None
                if target is not None:
                    if feed is None:
                        feed = WindowFeed(target)
                    try:
                        rgb = feed.next_frame()
                    except Exception as exc:
                        if version == self._generation:
                            self.source_error = str(exc)
                        self._wake.wait(.16)
                        continue
                    if rgb is None:
                        continue
                    bbox = dict(hwnd=target.hwnd,width=rgb.shape[1],height=rgb.shape[0])
                else:
                    if dx is None and fallback is None:
                        self.source_error = "区域捕获不可用，请检查 mss"
                        self._wake.wait(.2)
                        continue
                    bbox = self.viewfinder.get_capture_bbox()
                    if not bbox or min(bbox["width"],bbox["height"]) < 8:
                        self._wake.wait(.035)
                        continue
                with self._lock:
                    if version != self._generation or not self._active:
                        continue
                    if self._region != bbox:
                        self._epoch += 1
                        self.vm.yadi_epoch = self._epoch
                        self._region = bbox
                        self._pending = self._ready = None
                    epoch = self._epoch
                if target is None and dx is not None and dx.can_grab(bbox):
                    try:
                        rgb = dx.grab(bbox)
                    except Exception as exc:
                        self._problem("切换到兼容抓屏", exc)
                        dx.close()
                        dx = None
                if target is None and rgb is None and fallback is not None:
                    try:
                        rgb = fallback.grab(bbox)
                    except Exception as exc:
                        if isinstance(exc, MemoryError):
                            self.source_error = "系统内存不足，请缩小选区，稍后自动重试"
                            delay = 1.
                        else:
                            self.source_error = "取景失败，请把蓝框移回屏幕"
                            delay = .1
                        self._problem(self.source_error, exc)
                        self._wake.wait(delay)
                        continue
                if rgb is not None:
                    self.last_frame_size = (rgb.shape[1], rgb.shape[0])
                    # A slow detector or a congested GPU must not block raw
                    # preview. Only swap work needs to wait on the executor.
                    process = self._needs_swap()
                    with self._lock:
                        if self._active and self._epoch == epoch:
                            self.source_error = ""
                            if process:
                                if self._pending is not None:
                                    self.dropped += 1
                                self._pending = (epoch, rgb, t0)
                            else:
                                self._pending = None
                                self.last_error = ""
                                self.latency_ms = (time.monotonic()-t0)*1000
                                self._publish(rgb, rgb)
                    self._pump()
                self._stop.wait(max(.001, 1./self.target_fps - (time.monotonic()-t0)))
        except Exception as exc:
            self._problem("抓屏异常，点击继续重试", exc)
        finally:
            self.running = self._active = False
            if feed:
                feed.close()
            for backend in (dx, fallback):
                if backend is not None:
                    backend.close()

    def _pump(self):
        ex = getattr(self.vm, "_executor", None)
        if ex is None or self._stop.is_set():
            return
        with self._lock:
            if self._inflight is not None:
                return
            if self._jobs:
                key = next(iter(self._jobs))
                args = (key, self._jobs.pop(key))
            elif self._active and self._pending is not None:
                args = (None, self._pending)
                self._pending = None
            else:
                return
            self._inflight = args
            self._busy_since = time.monotonic()
        try:
            future = ex.submit(self._task, *args)
        except RuntimeError as exc:
            with self._lock:
                self._inflight = None
                if args[0] is not None and self._tickets.get(args[0]) is args[1][0]:
                    self._jobs.setdefault(*args)
            if not self._stop.is_set():
                self._problem("正在重建处理线程", exc)
            return
        future.add_done_callback(self._done)

    def _done(self, future):
        try:
            future.result()
        except Exception as e:
            self._problem("处理错误，已跳过本帧", e)
        finally:
            with self._lock:
                self._inflight = None
            self._wake.set()
            # The pending slot is replaced, never appended to.
            if not self._stop.is_set():
                self._pump()

    def _task(self, key, data):
        if self._stop.is_set():
            return
        if key is not None:
            ticket, func, callback = data
            try:
                result, error = func(), None
            except Exception as exc:
                result, error = None, str(exc) or type(exc).__name__
                self._problem("识别失败", exc)
            with self._lock:
                if self._tickets.get(key) is ticket:
                    self._results[key] = (ticket, callback, result, error)
            return
        epoch, raw, grabbed = data
        if not self._active or epoch != self._epoch:
            return
        vm = self.vm
        swap = self._needs_swap()
        result = raw
        if swap and time.monotonic() >= self._retry_after:
            try:
                result = vm.swap_video(raw, 0, False)
                # Finish the GPU work here. No stale CUDA/GL buffers can pile up
                # in Qt's event queue, even on slow multi-face frames.
                if not isinstance(result, np.ndarray):
                    result = result.detach().cpu().numpy()
                result = np.ascontiguousarray(result, dtype=np.uint8)
                self.last_error = ""
                self.failures = 0
            except Exception as exc:
                result = raw
                self.failures += 1
                self._retry_after = time.monotonic() + min(1., .12*self.failures)
                self._problem("本帧换脸失败，暂显原画并自动重试", exc)
        elif not swap:
            self.last_error = ""
        with self._lock:
            if self._active and epoch == self._epoch:
                self.latency_ms = (time.monotonic()-grabbed)*1000
                self._publish(raw, result)

    def _publish(self, raw, result):
        """Called under _lock by the capture or inference thread."""
        now = time.monotonic()
        self._ready = (raw, result)
        self._fps_count += 1
        if now - self._fps_t0 >= 1:
            self.measured_fps = self._fps_count / (now-self._fps_t0)
            self._fps_t0, self._fps_count = now, 0

