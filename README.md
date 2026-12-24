# Rope Yadi

<img src="rope/media/yadi.png" align="right" width="116" alt="Rope Yadi 黑发与四叶花图标">

Windows 中文人像工作台 · 0.1.1 · 本地开发分支 `rope-yadi`

基于 [Hillobar/Rope](https://github.com/Hillobar/Rope/tree/bf17d2305b127dde1c55ffe301c4ee0f32ae220b) 的 Qt 版本开发。保留文件处理和人脸配对，增加区域及窗口取景、三档预设和原画匹配。所有处理在本机执行。

0.1.1 修复了 RetinaFace 在 480、416、320 档查找人脸时的输出尺寸错误。实际输出不兼容时，当前检测会话会自动改用 640。

## 从这里开始

双击 **Rope Yadi.cmd**。首次启动默认为「实时」，停在欢迎页，手动选择来源后才会捕获或读入媒体。模型按需加载，第一次识别可能稍慢。

1. **本地媒体**　点左侧图像或视频。本机安装包含「YADI示例」，只打开原图。选错文件可以直接换，切换来源时会清理旧目标。
2. **区域捕获**　移动蓝框并从右下角调整尺寸，点「框选」可直接拖选屏幕。按 Esc 或右键取消。框定后锁定取景框，将独立预览放在选区外，避免画面套娃。
3. **窗口捕获**　从顶栏下拉菜单选一个窗口。采集客户区，跟随尺寸变化。最小化会暂停显示，恢复后继续。如果应用返回黑屏，请手动改用「区域捕获」。程序不会自行转为抓取桌面。

捕获可先暂停，点「查找人脸」后在底部选择目标，再从左侧指定已获授权的素材脸。需要处理多个人就逐个配对，最后启用处理。按住「对比」查看原画。独立预览按 F11 切换全屏，Esc 关闭。实时捕获用于预览和手动保存画面，视频录制使用本地媒体模式。

## 一键预设

| 预设 | 处理尺寸 | 检测尺寸 | 捕获上限 | 用途 |
| --- | ---: | ---: | ---: | --- |
| 实时 | 128 | 480 | 30 FPS | 低延迟取景，减少额外处理 |
| 均衡 | 256 | 640 | 24 FPS | 增强局部光影、方向柔化和颗粒匹配 |
| 高质量 | 256 | 640 | 15 FPS | 增加高保真缓存校正和 XSeg 遮罩，适合文件处理，依赖相应模型 |

上限只影响取景节奏。实际速度看预览状态行，悬停可查看跳帧数。捕获繁忙时只保留一个最新待处理帧。文件导出沿用原视频帧率。预设关闭旧版额外调色匹配和修复器以免叠加。暂停文件播放或结束录制后再切换。**撤销**恢复上次切换前的相关设置，**Ctrl+S** 保存当前参数供下次启动使用。

## 真实感引擎

在右侧「真实感引擎」打开「自然融合」。它在最终蒙版混合前处理人像区域，无需新增模型。

- **色调匹配、局部光影**　比较蒙版内的 RGB 统计，弱化极亮极暗像素的影响。以低分辨率亮度差匹配大范围光影。调色太重时先降低色调匹配。
- **清晰度跟随、方向性柔化**　根据原画边缘与高频强度微调锐度。方向由横纵细节差估计，遇到栅栏、条纹等强方向纹理时可降低或关闭。
- **原片颗粒**　提取原画平坦区的细微亮度残差，限制对轮廓的复制。光滑原画不会被强制加上随机噪点。
- **实时色调防闪**　仅连续取景时按目标平滑色偏。切换来源、暂停、重新分配或检测到较大变化时重置。过渡拖色可降低此项。

形状、遮挡和身份相似度仍受模型及原片影响。当前验证范围覆盖合成测试图、状态切换及原画播放，尚未用真人换脸验证融合效果和多人速度。

## 安装、故障排查和隐私

- 本机可复用相邻 `Rope-Bronze` 的 `venv` 与 `models`。独立安装优先使用本目录的 `venv`、`models`。源码包不含运行环境、模型或个人素材。请按上游要求准备依赖和模型，并遵守各自许可。
- 「设置 → 视频解码 → 兼容解码」默认开启，下次打开视频时生效。CPU 解码可避开某些硬件解码组件的崩溃，可能增加 CPU 开销。模型推理仍使用显卡。
- 启动日志在 `logs`，输出默认在 `Output`。点击「输出目录」可打开当前目录。启动失败可查看最新的 `run-*.log`。
- 个人素材放在 `Examples/Media` 与 `Examples/Faces`。本机快捷方式、样片、人脸特征、模型和保存配置均从版本管理中排除。仅在有权使用的素材上操作，发布前检查暂存区及所含文件。
- 源码中的图标为原创插画。没有本机示例时，欢迎页使用插画，并提供打开媒体文件夹的入口。

## 本地回归检查

在项目根目录用配套环境的 Python 执行以下命令。最后一项会短暂显示测试色块与取景框。请勿遮挡测试窗口。

```powershell
python -m rope.qt.tests.test_parameters
python -m unittest discover -s tests -v
python tests/check_queue.py
python tests/check_dpi.py
```

---

## 上游说明（原文保留）

<details>
<summary>展开 Rope 上游文档</summary>

<img width="2343" height="1375" alt="Screenshot 2026-07-11 132434" src="https://github.com/user-attachments/assets/abb3cfe1-9ec6-4ce5-b8fe-8c9de7a45294" />

Rope implements the insightface inswapper_128 model with a helpful GUI.
### [Discord](https://discord.gg/EcdVAFJzqp)

### [Donate](https://www.paypal.com/donate/?hosted_button_id=Y5SB9LSXFGRF2)

### ${{\color{Goldenrod}{\textsf{Last Updated 2026-07-11}}}}$ ###
### ${{\color{Goldenrod}{\textsf{Welcome to Rope-Bronze!}}}}$ ###

### Updates for Rope-Bronze: ###
* New, more responsive UI
* TRT Engine for better performance
* Batched inswapper for better 256 and 512 mode performance
* Settings tab for managing folders, models threading, benchmarking, ...
* New Likeness / Fidelity settings
* Color Matching (LAB) for accureate color matching
* XSeg masker
* Easier Embedding management. Drag and drop embeddings to reorder them.
* New Capture mode. Move and resize a window on your desktop to swap whatever is in it.

### Install from scratch:
```cmd
py -3.12 -m venv venv
```
```cmd
venv\Scripts\activate
```
```cmd
pip install -r requirements.lock.txt
```
Also, copy models from the Rope-Bronze Models Release to somewhere on your drive. In settings, select the folder they were copied to (you have to unzip them).

### Disclaimer: ###
Rope is a personal project that I'm making available to the community as a thank you for all of the contributors ahead of me.
I've copied the disclaimer from [Swap-Mukham](https://github.com/harisreedhar/Swap-Mukham) here since it is well-written and applies 100% to this repo.
 
I would like to emphasize that our swapping software is intended for responsible and ethical use only. I must stress that users are solely responsible for their actions when using our software.

Intended Usage: This software is designed to assist users in creating realistic and entertaining content, such as movies, visual effects, virtual reality experiences, and other creative applications. I encourage users to explore these possibilities within the boundaries of legality, ethical considerations, and respect for others' privacy.

Ethical Guidelines: Users are expected to adhere to a set of ethical guidelines when using our software. These guidelines include, but are not limited to:

Not creating or sharing content that could harm, defame, or harass individuals. Obtaining proper consent and permissions from individuals featured in the content before using their likeness. Avoiding the use of this technology for deceptive purposes, including misinformation or malicious intent. Respecting and abiding by applicable laws, regulations, and copyright restrictions.

Privacy and Consent: Users are responsible for ensuring that they have the necessary permissions and consents from individuals whose likeness they intend to use in their creations. We strongly discourage the creation of content without explicit consent, particularly if it involves non-consensual or private content. It is essential to respect the privacy and dignity of all individuals involved.

Legal Considerations: Users must understand and comply with all relevant local, regional, and international laws pertaining to this technology. This includes laws related to privacy, defamation, intellectual property rights, and other relevant legislation. Users should consult legal professionals if they have any doubts regarding the legal implications of their creations.

Liability and Responsibility: We, as the creators and providers of the deep fake software, cannot be held responsible for the actions or consequences resulting from the usage of our software. Users assume full liability and responsibility for any misuse, unintended effects, or abusive behavior associated with the content they create.

By using this software, users acknowledge that they have read, understood, and agreed to abide by the above guidelines and disclaimers. We strongly encourage users to approach this technology with caution, integrity, and respect for the well-being and rights of others.

Remember, technology should be used to empower and inspire, not to harm or deceive. Let's strive for ethical and responsible use of deep fake technology for the betterment of society.

</details>
