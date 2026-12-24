"""Explicit client-window capture. No desktop fallback, even on failure."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as c
from ctypes import wintypes as w
import os
import threading
import time
import numpy as np

@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    title: str

if os.name == "nt":
    U, G = c.WinDLL("user32", use_last_error=True), c.WinDLL("gdi32", use_last_error=True)
    EnumProc = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def function(lib, name, result, *args):
        f = getattr(lib,name)
        f.argtypes, f.restype = args, result
        return f
    enum = function(U,"EnumWindows",w.BOOL,EnumProc,w.LPARAM)
    visible = function(U,"IsWindowVisible",w.BOOL,w.HWND)
    iconic = function(U,"IsIconic",w.BOOL,w.HWND)
    hung = function(U,"IsHungAppWindow",w.BOOL,w.HWND)
    rect = function(U,"GetClientRect",w.BOOL,w.HWND,c.POINTER(w.RECT))
    get_title = function(U,"GetWindowTextW",c.c_int,w.HWND,w.LPWSTR,c.c_int)
    proc = function(U,"GetWindowThreadProcessId",w.DWORD,w.HWND,c.POINTER(w.DWORD))
    print_client = function(U,"PrintWindow",w.BOOL,w.HWND,w.HDC,w.UINT)
    make_dc = function(G,"CreateCompatibleDC",w.HDC,w.HDC)
    free_dc = function(G,"DeleteDC",w.BOOL,w.HDC)
    make_dib = function(G,"CreateDIBSection",w.HANDLE,w.HDC,c.c_void_p,w.UINT,c.POINTER(c.c_void_p),w.HANDLE,w.DWORD)
    select = function(G,"SelectObject",w.HANDLE,w.HDC,w.HANDLE)
    destroy = function(G,"DeleteObject",w.BOOL,w.HANDLE)
    flush = function(G,"GdiFlush",w.BOOL)

def _pid(handle):
    pid=w.DWORD()
    proc(handle,c.byref(pid))
    return pid.value

def choices():
    if os.name != "nt":
        return []
    items=[]
    @EnumProc
    def visit(hwnd, _):
        pid=_pid(hwnd)
        if pid and pid!=os.getpid() and visible(hwnd) and not iconic(hwnd):
            r=w.RECT()
            title=c.create_unicode_buffer(512)
            if (rect(hwnd,c.byref(r)) and r.right>=80 and r.bottom>=80 and
                    get_title(hwnd,title,len(title)) and title.value.strip() not in ("","Program Manager")):
                items.append(Target(hwnd,pid,title.value.strip()))
        return True
    enum(visit,0)
    return items

class _Buffer:
    def __init__(self):
        self.dc=make_dc(None)
        if not self.dc:
            raise RuntimeError("无法创建捕获缓冲区")
        self.size=None
        self.bmp=self.previous=None

    def release(self):
        if self.bmp:
            if self.previous:
                select(self.dc,self.previous)
            destroy(self.bmp)
        self.bmp=self.previous=self.size=None

    def close(self):
        self.release()
        free_dc(self.dc)

    def render(self,target):
        hwnd=target.hwnd
        if _pid(hwnd)!=target.pid:
            raise RuntimeError("窗口已关闭，请重新选择")
        if not visible(hwnd) or iconic(hwnd):
            raise RuntimeError("窗口已最小化，恢复窗口后自动继续")
        if hung(hwnd):
            raise RuntimeError("目标窗口暂时没有响应")
        r=w.RECT()
        if not rect(hwnd,c.byref(r)) or min(r.right,r.bottom)<16:
            raise RuntimeError("窗口尺寸过小")
        width,height=r.right,r.bottom
        if width*height>20_000_000:
            raise RuntimeError("窗口过大，请改用区域捕获")
        if self.size!=(width,height):
            self.release()
            # BITMAPINFOHEADER, negative height means top-down BGRA.
            header=(c.c_int32*11)(40,width,-height,(32<<16)|1,0,0,0,0,0,0,0)
            bits=c.c_void_p()
            self.bmp=make_dib(self.dc,c.byref(header),0,c.byref(bits),None,0)
            if not self.bmp or not bits.value:
                raise RuntimeError("窗口捕获内存不足")
            self.previous=select(self.dc,self.bmp)
            if not self.previous:
                raise RuntimeError("无法获取窗口缓冲区")
            self.surface=np.ctypeslib.as_array((c.c_ubyte*(width*height*4)).from_address(bits.value)).reshape(height,width,4)
            self.size=(width,height)
        self.surface.fill(0)
        if not print_client(hwnd,self.dc,3):
            raise RuntimeError("窗口不支持直接捕获，请切换到区域捕获")
        flush()
        if not self.surface[::8,::8,:3].any():
            raise RuntimeError("窗口返回黑屏，可改用区域捕获")
        return np.ascontiguousarray(self.surface[:,:,2::-1])

class WindowFeed:
    """A nonresponsive application must not block the viewfinder or Qt event loop."""
    def __init__(self, target):
        self.target=target
        self.ready=threading.Event()
        self.demand=threading.Event()
        self.stopped=threading.Event()
        self.stamp=time.monotonic()
        self.result=None
        self.worker=threading.Thread(target=self._loop,daemon=True,name="yadi-client")
        self.demand.set()
        self.worker.start()

    def close(self):
        self.stopped.set()
        self.demand.set()

    def _loop(self):
        buf=None
        try:
            while self.demand.wait():
                self.demand.clear()
                if self.stopped.is_set():
                    break
                try:
                    if buf is None:
                        buf=_Buffer()
                    self.result=buf.render(self.target)
                except MemoryError:
                    self.result="系统内存不足，请缩小目标窗口"
                except Exception as e:
                    self.result=str(e) or type(e).__name__
                self.ready.set()
        finally:
            if buf:
                buf.close()

    def next_frame(self):
        if not self.ready.wait(.028):
            if time.monotonic()-self.stamp > 1.5:
                raise RuntimeError("等待目标窗口响应，可切换区域捕获")
            return None
        frame=self.result
        self.ready.clear()
        self.stamp=time.monotonic()
        self.demand.set()
        if isinstance(frame,str):
            raise RuntimeError(frame)
        return frame
