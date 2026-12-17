# 验收单 — 本地脱敏日志与安装包分发

> 验收基线：a71056e

## 这次改了什么
现在有中文安装向导（当前用户安装、无需管理员）和根目录使用说明；程序把脱敏日志写到本机用户目录并按 1MB×3 轮转，托盘右键新增「打开日志文件夹」；卸载时自动移除开机自启，并询问是否同时删除设置与日志（默认保留）。

## 环境准备
1. 若之前有源码启动的语音助手在运行，请先右键托盘「语」→「退出语音助手」。
2. 安装包路径：`C:\语音助手\dist\installer\VoiceAssistant-Setup-0.1.0.exe`。
3. 默认安装目录：`%LOCALAPPDATA%\Programs\VoiceAssistant`；用户配置/日志目录：`%APPDATA%\VoiceAssistant`。

## 逐项验收（人工项 2 条，验完勾「通过」即可）

### 1. 用安装包安装并完成一次真实语音对话（AC-1）
- 操作：1) 双击运行 `VoiceAssistant-Setup-0.1.0.exe`，按中文向导完成安装（默认当前用户目录，无需管理员）2) 启动已安装的 `VoiceAssistant.exe`，右键托盘「语」→「设置…」，在 Key 框粘贴你的 DeepSeek API Key 并保存（如 Key 框提示已配置可留空）3) 按住当前热键（默认 `Ctrl+Shift+Space`，若保留了上次设置可能是 `Ctrl+Shift+F`）说「你好，介绍一下你自己」后松开
- 预期：安装向导为中文且无需管理员权限；已安装程序正常启动，填 Key 后胶囊出错提示消失；长按热键能听到开始/结束音效并得到语音回答
- [ ] 通过

### 2. 日志入口、单实例、自启切换与卸载选择（AC-6）
- 操作：1) 右键托盘「语」→「打开日志文件夹」，打开 `voice-assistant.log` 看中文日志与是否无 API Key 2) 再次双击已安装的 `VoiceAssistant.exe`，观察托盘是否仍只有一个实例 3) 在设置窗确认「开机自动启动」为开并点保存（把自启注册表刷新为安装目录 exe；可用 `reg query HKCU\Software\Microsoft\Windows\CurrentVersion\Run /v VoiceAssistant` 核对）4) 从「设置 → 应用」或开始菜单卸载，询问「是否同时删除…」时先选「否」；确认程序目录与自启项被移除、配置日志仍在（可再安装一次或直接打开 `%APPDATA%\VoiceAssistant` 核对；若想彻底清理可再卸载一次选「是」）
- 预期：日志目录可打开、日志中文可读且不含 API Key；重复启动不出现第二实例；自启项指向安装目录 exe；卸载中文询问默认保留，选「否」保留配置日志、选「是」删除 `%APPDATA%\VoiceAssistant`
- [ ] 通过

## 已自动验证
其余 4 条（AC-2~AC-5）已由 eo-test 独立验证通过（198 项 pytest 通过），见 test.md；implement 自验见 implement.md「自验」节。

---
对我说「带我验收」，我按本单逐项带你走：起环境、指路，你只逐项表态。
