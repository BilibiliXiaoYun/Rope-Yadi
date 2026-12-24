"""Parameter definitions and UI presets. Does not depend on Qt, ONNX or torch."""
ENGINE = [
    ("YadiEnabledSwitch", "自然融合", True, "跟随原片的色调、光影与细节。关闭后保留原有处理链。"),
    ("YadiToneSlider", "色调匹配", 64, "匹配蒙版内的亮度、色温和颜色偏移。保留手动调色。"),
    ("YadiLightSlider", "局部光影", 40, "只提取大范围亮度变化，避免把原五官细节贴回。"),
    ("YadiDetailSlider", "清晰度跟随", 62, "根据边缘能量差异调整锐度。参考画面模糊时，适当柔化合成区域。"),
    ("YadiMotionSlider", "方向性柔化", 0, "根据原画中的方向差异进行柔化。适合有单向拖影的素材。"),
    ("YadiGrainSlider", "原片颗粒", 45, "在平坦区域提取原画的细微亮度残差，避开眼睛与嘴部的轮廓。"),
    ("YadiSmoothSlider", "实时色调防闪", 50, "实时捕获按目标平滑色调变化。过场、重新配对或暂停后重置。"),
]
KEYS = [x[0] for x in ENGINE]

def _profile(size, detector, workers, fps, tone, light, detail, motion, grain, smooth, quality):
    return dict(
        SwapperTypeTextSel=str(size), DetectInputSizeTextSel=str(detector),
        ThreadsSlider=workers, CaptureFPSSlider=fps,
        ColorMatchSwitch=False, RestorerSwitch=False, StrengthSwitch=False,
        HighFidelitySwitch=False, FaceParserSwitch=False, DFLXSegSwitch=False,
        OccluderSwitch=False, VideoQualSlider=quality, YadiEnabledSwitch=True,
        YadiToneSlider=tone, YadiLightSlider=light, YadiDetailSlider=detail,
        YadiMotionSlider=motion, YadiGrainSlider=grain, YadiSmoothSlider=smooth,
    )

PROFILES = {
    "实时": _profile(128, 480, 2, 30, 64, 40, 62, 0, 45, 50, 20),
    "均衡": _profile(256, 640, 2, 24, 70, 55, 72, 20, 55, 60, 18),
    "高质量": dict(_profile(256, 640, 1, 15, 78, 64, 80, 34, 64, 68, 16),
                  HighFidelitySwitch=True, HighFidelityModeTextSel="Cached",
                  HighFidelityAlphaSlider=50, DFLXSegSwitch=True),
}
NOTES = {
    "实时": "128 换脸 · 480 检测 · 上限 30 帧/秒。降低延迟，适合屏幕捕获。",
    "均衡": "256 换脸 · 640 检测 · 上限 24 帧/秒。加强光影和颗粒匹配。",
    "高质量": "256 换脸 · 640 检测 · 双次高保真 + XSeg · 上限 15 帧/秒。优先用于文件导出。",
}

def profile_name(params):
    return next((key for key, values in PROFILES.items()
                 if all(params.get(k) == v for k,v in values.items())), "自定义")
