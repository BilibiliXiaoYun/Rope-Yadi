from pathlib import Path
import os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path.cwd()))
from rope.qt.window_capture import WindowCapture
import numpy as np
class Screen:
    counter=0
    def get_capture_bbox(self):
        return dict(left=0,top=0,width=88,height=96)
    def grab(self,box):
        self.counter += 1
        return np.full((box['height'],box['width'],3),self.counter%250,np.uint8)
    def close(self):pass
class Model:
    _executor=ThreadPoolExecutor(3)
    control=dict(SwapFacesButton=True)
    found_faces=[dict(SourceFaceAssignments=['test'],AssignedEmbedding=1)]
    release=threading.Event()
    started=threading.Event()
    calls=active=peak=0
    def swap_video(self,img,*other):
        self.active+=1
        self.peak=max(self.peak,self.active)
        self.calls+=1
        try:
            if self.calls==1:
                self.started.set()
                self.release.wait(5)
            if self.calls==2:
                raise ValueError("injected error")
            time.sleep(.05)
            return img+1
        finally:
            self.active-=1
screen=Screen()
vm=Model()
cap=WindowCapture(screen,vm,lambda:dict(ThreadsSlider=3,CaptureFPSSlider=60))
cap._make_backends=lambda:(None,screen)
def wait_for(f,t=2):
    end=time.monotonic()+t
    while time.monotonic()<end:
        value=f()
        if value is not False and value is not None:return value
        time.sleep(.004)
    raise AssertionError(f)
try:
    cap.start()
    assert vm.started.wait(1)
    time.sleep(1.25)
    assert cap.waiting()[1]>1.2
    assert vm.calls==1 and screen.counter>35
    print('blocked swap: grabs',screen.counter,'inference',vm.calls,'waiting',cap.waiting())
    vm.control['SwapFacesButton']=False
    cap.invalidate()
    now=time.monotonic()
    a,b=wait_for(cap.poll,.5)
    print("raw recovered in ms",int((time.monotonic()-now)*1000))
    assert np.array_equal(a,b) and int(a[0,0,0])>35 and not vm.release.is_set()
    vm.release.set()
    wait_for(lambda:cap._inflight is None)
    vm.control['SwapFacesButton']=True
    cap.invalidate()
    wait_for(lambda:cap.failures==1)
    wait_for(lambda:cap.failures==0)
    a,b=wait_for(cap.poll)
    assert int(b[0,0,0])==int(a[0,0,0])+1
    assert vm.peak==1
    cap.pause()
    results=[]
    def done(r,e):
        assert threading.current_thread() is threading.main_thread()
        results.append(r)
    for i in range(20):
        cap.request("find",lambda i=i:i,done)
    wait_for(lambda:"find" in cap._results)
    cap.poll()
    assert results==[19],results
    assert cap.poll() is None
    cap.resume()
    wait_for(cap.poll)
    cap.pause(cancel=True)
    cap.stop()
    assert not cap.running
    print('Queue tests PASS. peak inference concurrency',vm.peak)
finally:
    vm.release.set()
    cap.stop()
    vm._executor.shutdown()
