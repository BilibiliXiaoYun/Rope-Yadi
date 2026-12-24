"""Simplified Chinese display strings only. Keep enum values and settings keys intact."""
_STRINGS = """
Start Rope|启动 Rope Yadi
Compatible video decoding|兼容解码|使用 CPU 解码视频，避免部分显卡解码组件导致的闪退。下次打开视频时生效，关闭后优先尝试显卡解码。
Output Folder|输出文件夹
Embedding File|人脸特征文件
Clear VRAM|释放显存|卸载当前模型，下一次使用时重新加载。
Benchmark|性能测试|按最快速度处理当前视频，在日志中查看性能报告。
Benchmark (Headless)|后台测速|跳过预览刷新，测量视频处理速度。再次点击停止。
Select Target Videos Folder|选择视频或图片文件夹|从这里载入要处理的视频或图片。屏幕捕获可以直接使用蓝框。
Select Source Faces Folder|选择素材脸文件夹|选择用来替换目标的头像文件夹。按住 Ctrl 可多选融合。
Enable Audio|播放声音|视频预览时播放原声，实时捕获只读取画面。
Show Mask|查看蒙版|检查换脸区域与边缘。多人画面显示首个匹配的蒙版，关闭后显示整幅画面。
Save Image|保存当前画面|把当前预览保存为 PNG。可在设置中指定输出文件夹。
Auto Swap|自动换脸
Timeline Start|回到开头
Nudge Left|上一帧
Record|录制|先点击录制，再点播放开始导出。再次点击结束并封装文件。
Play|播放或暂停|按空格或点击预览暂停、继续播放或捕获。
Nudge Right|下一帧
Add Marker|添加标记|将当前帧的参数保存为标记。
Delete Marker|删除标记
Previous Marker|上一个标记
Next Marker|下一个标记
Find Faces|查找人脸|从当前原画查找目标。先点下方目标脸，再选左下方的素材脸。
Clear Faces|清空目标|清空所有目标和配对，不会删除素材。
Swap Faces|换脸|打开后，只替换已经指定素材的目标。再次点击查看原画。
Delete Embedding|删除人脸特征
Save Parameters|保存参数|把当前参数保存到 saved_parameters.json，下次启动自动读取。
Load Parameters|载入参数|读取上次保存的参数。
Load Defaults|恢复默认|恢复内置参数，点击保存参数后才会覆盖已保存的设置。
Find Similar|查找相似脸
Capture Play/Pause|暂停或继续捕获
Reopen Viewfinder|找回蓝框
Mode:|模式|视频模式打开本地媒体，屏幕捕获取蓝框内的实时画面。
Restorer|人脸修复|提升面部细节，过强可能改变五官。多人预览卡顿时可关闭。
Restorer Type|修复模型|选择修复模型，首次使用可能需要等待加载。
Detection Alignment|修复对齐|决定修复前如何对齐人脸。融合模式兼顾检测位置和参考位置。
Blend|混合比例|调整修复结果占比，降低可保留更多原有纹理。
Similarity Threshold|匹配阈值|多人互串时提高阈值，转头就漏换时适当降低。过低也会把不同目标合并。
Orientation|旋转校正|手动旋转画面后再检测人脸，适合横拍或倒置素材。
Auto-detect Orientation|自动判断方向|自动尝试合适的检测方向，会增加检测开销。
Angle|角度|调整检测时的画面旋转角度。
Strength|换脸强度|增加换脸次数会提高处理耗时。
Amount|强度值|调整替换的程度。多人实时预览建议从默认值开始。
Color Match (LAB)|自动匹配肤色|在 LAB 色彩空间内匹配目标的亮度与色调。
Likeness|相似度|控制素材人脸特征的影响程度。
Distinctiveness|特征强化|增强与平均脸的差异。过强会使五官变形。
High Fidelity (2-pass)|双次高保真|额外进行一次处理以校正身份偏差，速度会降低。
HF Correction|校正力度|调整高保真处理的修正幅度。
HF Refine Cache|重算校正|在下一次换脸时重算已配对人脸的校正量。
HF Clear Cache|清空校正|移除缓存的校正结果。
Top Border Distance|上边距|控制额头方向的蒙版范围。
Sides Border Distance|左右边距|控制脸颊两侧的蒙版范围。
Bottom Border Distance|下边距|控制下巴方向的蒙版范围。
Border Blend|边缘羽化|软化蒙版边缘，减轻接缝。
Overall Mask Blend|整体羽化|控制最终合成蒙版的过渡宽度。
Differencing|差异蒙版|根据换脸前后的画面差异选择融合区域。
Difference Amount|差异阈值|控制多少细小变化能进入蒙版。
Occluder|遮挡保护|检测并保留经过脸前的手、头发等遮挡物。
Occluder Size|遮挡范围|调整遮挡保护边缘。
DFL XSeg Mask|XSeg 蒙版|使用 DFL XSeg 进行面部分割。
XSeg Size|XSeg 范围|调整 XSeg 蒙版的收缩或扩张。
XSeg Blur|XSeg 羽化|平滑 XSeg 蒙版边缘。
Face Parser|面部分区|识别不同面部区域，分别调节嘴部与背景的融合。
Background|背景区域|调整脸部与背景的分界。
Mouth|嘴部区域|调整原嘴部的保留范围。
Color Adjustments|手动调色|单独调整合成脸的明暗和色彩。
Red|红色
Green|绿色
Blue|蓝色
Gamma|伽马|调节中间调亮度。
Contrast|对比度
Saturation|饱和度
Input Face Adjustments|人脸对齐微调|脸部有轻微偏移时手动调整关键点和缩放。
KPS - X|关键点横移
KPS - Y|关键点纵移
KPS - Scale|关键点缩放
Face Scale|人脸缩放
Find Similar Threshold|相似脸阈值
Threads|处理线程|增加视频并行线程会占用更多显存。屏幕捕获只处理最新一帧。
Model Sessions|模型会话|共享模式节省显存。独立模式为每个工作线程加载会话。
Detection Type|检测模型|选择定位人脸的模型。
Detect Input Size|检测分辨率|多人或小脸建议 640，降低分辨率可节省检测时间。
Detect Score|检测置信度|误检多时提高，漏检时适当降低。
Record Type|录制方式|选择 FFmpeg 或 OpenCV 编码。
FFMPEG Quality|编码质量|控制 FFmpeg 输出的压缩程度。
Merge Math|融合方式|多选素材时按所选方式合并特征。默认使用均值。
Swapper Resolution|换脸分辨率|多人实时预览先用 128，需要更多细节再试 256 或 512。
Capture FPS|捕获帧率上限|限制每秒取景次数。实际处理速度取决于人脸数量和显卡负载。
Capture Border|取景框粗细
Lock Capture Region|锁定取景框
Always On Top|取景框置顶
Select Output Folder|选择输出文件夹
Select Embedding File|选择人脸特征文件
Select Media Folder|选择视频或图片文件夹
Select Faces Folder|选择素材脸文件夹
Delete Emb|删除特征
Save Params|保存参数
Load Params|载入参数
Refine|重新计算
Clear|清空
Video|视频
Capture|屏幕捕获
Original|原始
Reference|参考
Cached|使用缓存
Per-frame|逐帧计算
Shared|共享
Per-Thread|各线程独立
Mean|均值
Median|中值
Sph|球面
Geo|几何
Qual|质量
Similarity|目标匹配
Swapper|换脸设置
Likeness / Fidelity|相似度与保真
Masking|蒙版与遮挡
Color|色彩
Face Adjustments|人脸调整
Threading|性能与线程
Detection|人脸检测
Recording|视频录制
Directories / Files|文件夹与文件
Models|模型管理
Actions|常用操作
"""
TEXT, INFO = {}, {}
for row in _STRINGS.strip().splitlines():
    key, label, *tips = row.split("|")
    TEXT[key] = label
    INFO[key] = tips[0] if tips else label

def zh(text):
    return TEXT.get(text, text)

def zh_mode(mode):
    return {"Blend": "融合"}.get(mode, zh(mode))

def localize_parameters(params):
    from dataclasses import replace
    from rope.yadi.profiles import ENGINE
    yadi_info = {k:info for k,_,_,info in ENGINE}
    for p in params:
        tip = yadi_info.get(p.name, INFO.get(p.label, p.label))
        if p.name == "HighFidelityModeTextSel":
            tip = "缓存模式复用校正结果，逐帧计算会增加显卡负载。"
        _info[p.name] = tip
        yield replace(p, label=zh(p.label))

_info = {}
def info(name):
    return _info.get(name, "")
