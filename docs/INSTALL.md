# 安装与排障

[返回主页](../README.md) · [English](EN.md) · [更新记录](../CHANGELOG.md)

## 首次安装

建议把项目解压在有足够可用空间的本地盘。依赖、模型、下载缓存和首次运行生成的 TensorRT 引擎都会占用空间。以下步骤面向 Windows 11 x64 和 NVIDIA 显卡。当前开发环境使用 Python 3.12、PyTorch 2.11.0+cu128、ONNX Runtime GPU 1.26.0 和 PySide6 6.11.0。

### 路线一　已有 Rope-Bronze

把两个目录并排放置。保留旧版目录结构，双击 `Rope-Yadi\Rope Yadi.cmd`。启动器优先使用自己目录中的 `venv`，找不到时会尝试相邻的 `Rope-Bronze\venv`。首次启动也会寻找相邻的模型目录。已有配置可在「设置」里调整。

```text
工作目录/
├── Rope-Bronze/
│   ├── venv/Scripts/pythonw.exe
│   └── models/
└── Rope-Yadi/
    ├── Rope Yadi.cmd
    └── rope/
```

共享环境和模型时，修改依赖会影响两个版本。各自的界面配置、参数、启动日志和默认输出目录独立。

### 路线二　新建环境

安装 64 位 Python 3.12 并准备支持 CUDA 的驱动。获取 [Release](https://github.com/BilibiliXiaoYun/Rope-Yadi/releases/latest) 的源码包，完整解压，在含 `Rope Yadi.cmd` 的目录打开 PowerShell。

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\venv\Scripts\python.exe -c "import torch, onnxruntime as ort; print(torch.cuda.is_available(), ort.get_available_providers())"
```

最后一行应显示 CUDA 可用，且提供器列表里有 `CUDAExecutionProvider`。依赖锁文件来自上游，实际可用性还取决于驱动与软件包源。需要录制视频时，将 FFmpeg 加入 PATH 并运行 `ffmpeg -version` 检查。

## 模型放置

[上游 Bronze 模型页](https://github.com/Hillobar/Rope/releases/tag/Bronze) 提供模型文件。请核对你使用的模型许可。把解压后的 ONNX 放在项目根目录下的 `models`，或在设置中选中直接包含 ONNX 的目录。

| 文件 | 用途 |
| --- | --- |
| `det_10g.onnx` | 默认 RetinaFace 检测 |
| `w600k_r50.onnx` | ArcFace 素材识别及手动配对 |
| `inswapper_128.fp16.onnx` | 基础换脸模型 |
| `scrfd_2.5g_bnkps.onnx` | 可选 SCRDF 检测 |
| `dfl_xseg.onnx` | 高质量预设的 XSeg 蒙版 |

开启特定修复器或遮挡处理时还需相应模型。首次载入可能生成缓存，模型目录需可写。请先试「实时」档，用一张有权使用的照片验证「查找人脸」。

## 登录与文件位置

本地处理无需登录 GitHub。启动器将运行日志写到 `logs`，临时文件放在 `runtime`，默认输出到 `Output`。目录配置记录在 `data.json`，Ctrl+S 保存到 `saved_parameters.json`。更新时保留自己的配置、素材和输出，先退出旧程序再启动新版。

## 故障排查

| 现象 | 处理方式 |
| --- | --- |
| 启动器提示环境缺失 | 检查 `venv\Scripts\pythonw.exe` 是否存在。留意解压后多出的同名子目录。 |
| 窗口黑屏 | 恢复最小化的窗口。应用不提供可读窗口画面时，手动改用区域捕获。 |
| 取景不准或画面套娃 | 点「居中」后重新框选，试着在单块显示器内圈定范围，把预览移到选区外。 |
| 找不到小脸 | 改用「均衡」或把检测分辨率调至 640，暂停在更清晰的帧。检测阈值与手动配对阈值是两项设置。 |
| 提示 7200 与 12800 不匹配 | 检查标题栏版本，关闭旧进程后重开新版。0.1.1 起支持动态输出尺寸。 |
| 全部人脸没有生效 | 选择区域或窗口，打开「全部人脸」，确认已选中可识别的素材且「换脸」开启。若需要保留路人原貌，请切回逐人配对。 |
| 卡顿、内存或显存不足 | 缩小选区、切到「实时」，停用额外修复器，检查可用内存、显存和系统盘空间。 |
| 播放视频时退出 | 启用「设置 → 视频解码 → 兼容解码」，再重新打开文件。CPU 解码可能增加处理器负载。 |

仍有问题时，可在 [Issues](https://github.com/BilibiliXiaoYun/Rope-Yadi/issues/new/choose) 提供去掉个人路径和素材名的报错摘要。
