# 参与 Rope Yadi

请以 `rope-yadi` 为目标分支，说明问题、改动和验证范围。涉及界面的改动可以附空素材库截图。请不要提交本机媒体、模型、缓存、嵌入向量、账号信息、完整日志或个人配置。

## 检查命令

在完成[环境安装](docs/INSTALL.md)后，从仓库根目录运行以下命令。

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe -m rope.qt.tests.test_parameters
.\venv\Scripts\python.exe tests/check_queue.py
.\venv\Scripts\python.exe tests/check_dpi.py
```

最后一项需要交互式 Windows 桌面，会短暂显示测试图案和取景框。运行时不要遮挡测试窗口。队列检查会主动注入一次错误，随后应自动恢复。

## 改动验证清单

- 检查实时、均衡、高质量和撤销。核对参数保存、重新加载及旧配置读取。
- 依次测试区域捕获、窗口尺寸变化、最小化和恢复。关闭后确认采集停止。
- 全部人脸模式覆盖空画面、新入镜、顺序变化、素材替换、手动恢复和来源切换。确保自动模式不会延续到本地文件。
- 区分实际检测、模拟关键点和真实渲染测试。注明设备、帧尺寸、检测档位与测量方法。请勿把捕获上限当成换脸测速。

0.2.0 的自动模式使用合成画面、模拟关键点和空渲染器验证了控制流程。此测试不能说明多人画质、身份相似度或实际帧率。
