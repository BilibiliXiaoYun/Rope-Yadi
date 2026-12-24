# Rope Yadi for Windows

[中文主页](../README.md) · [Download](https://github.com/BilibiliXiaoYun/Rope-Yadi/releases/latest) · [Upstream](https://github.com/Hillobar/Rope) · [Report a bug](https://github.com/BilibiliXiaoYun/Rope-Yadi/issues/new/choose)

Rope Yadi is a Windows desktop fork of Rope-Bronze. The interface is in Simplified Chinese. It supports local image and video processing, live region or application-window previews and automatic or manual face assignment. Processing runs locally.

![Rope Yadi with an empty media library](workspace.png)

## Install

Use a 64-bit Windows 11 PC with a CUDA-capable NVIDIA GPU and Python 3.12. Extract the release archive. In PowerShell, run these commands from the project root.

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

Obtain the [upstream models](https://github.com/Hillobar/Rope/releases/tag/Bronze) under their respective terms. Extract them into `models`. Start with `det_10g.onnx`, `w600k_r50.onnx` and `inswapper_128.fp16.onnx`. The high quality preset also needs `dfl_xseg.onnx`. Install FFmpeg for video recording.

Double-click **Rope Yadi.cmd**. The launcher prefers a local `venv` and can reuse a sibling `Rope-Bronze\venv`. Weights, drivers, personal examples and Python packages are separate from the source release.

## Controls

| Chinese UI | Action |
| --- | --- |
| 区域捕获 / 窗口捕获 | Capture a region or choose a specific application. Keep the preview outside the region. |
| 全部人脸 | Enable All Faces and select a source from the left column. This source applies to every detected face, including new arrivals. All Faces is off by default and limited to live capture. |
| 查找人脸 | In manual mode, find faces, click a target, then choose its source. Repeat for other targets. |
| 换脸 | Toggle processing. Turning off All Faces restores manual assignments. Changing capture source or leaving live capture clears the automatic assignment. |
| 暂停捕获 / 按住对比 | Pause with Space or hold Compare to inspect the input frame. |
| 独立预览 | Open a second preview. F11 toggles full screen and Esc closes it. |
| 实时 / 均衡 / 高质量 | Choose Live, Balanced or High Quality. Capture limits are 30, 24 and 15 FPS respectively. Performance depends on the hardware and number of faces. |
| 本地媒体 / 输出目录 | Open local files or the output folder. Live capture supports preview and stills. Video recording uses local media. |

The matching controls adjust color, low-frequency lighting, sharpness, directional softness and fine texture. Temporal smoothing runs in live mode. Detection can miss faces. Fast movement, occlusions and scene changes can cause flicker.

Use only material you are authorized to process. Everyone in view should explicitly agree to the use, especially in All Faces mode. Disclose synthetic edits when sharing. Do not publish faces, embeddings or unredacted logs in issues. See the [original disclaimer](UPSTREAM.md) and [security policy](../SECURITY.md).
