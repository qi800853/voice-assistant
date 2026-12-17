---
id: packaging-logs
seq: 4
title: 本地脱敏日志与安装包分发
summary: 本地脱敏轮转日志、托盘日志入口，以及 PyInstaller + Inno Setup 中文安装向导与使用说明
brief: 本地 1MB×3 脱敏日志与托盘「打开日志文件夹」，PyInstaller 目录产物 + Inno Setup 中文安装向导（当前用户安装、卸载可选保留或删除设置与日志），根 README 与随包使用说明齐全。自动 198 项测试与人工验收均通过。
status: archived
type: feature
gates: [plan-review, test, code-review]
base_commit: d035504
commits: [a71056e, 8acbed1, b8a3814, caf5bbb, 22e25a2, c161625, 8a62400, f6bc9db]
created: 2026-12-18
---

# #4 本地脱敏日志与安装包分发

## §1 解决什么问题
M3 还剩「本地脱敏日志」「打包分发与使用说明」两个出口：现在只能从源码运行、日志只在终端，非开发者没有安装包和上手说明，出问题也没有可查看的日志文件。
已定：
- 打包形态：PyInstaller 目录产物 + Inno Setup 安装向导，中文界面、仅当前用户安装到 `%LOCALAPPDATA%\Programs\VoiceAssistant`、无需管理员权限（用户确认）
- 卸载：移除程序文件与开机自启注册表项，并用中文询问是否删除用户设置与日志，默认保留（用户确认）
- 本地日志：`%APPDATA%\VoiceAssistant\logs\voice-assistant.log`，按 1MB×3 轮转并沿用现有脱敏；托盘右键菜单新增「打开日志文件夹」（用户确认）
- 使用说明：仓库根 `README.md` 用户向说明 + 安装包内附带 `使用说明.txt`（假设）
- 工具事实：本机已有 Inno Setup 6（`ISCC.exe`，仅英文语言包）；PyInstaller 待用 uv 安装进 `.venv`；构建产物放 `dist/` 且不入库；现有用户真实自启项指向开发 `pythonw.exe`，安装后重新保存自启会切到安装目录 exe

## §2 完成后我应该看到什么
- [x] AC-1 [人工·阻塞] 运行中文安装向导（当前用户、无需管理员）完成安装；启动已安装的 `VoiceAssistant.exe`，在设置窗填入 Key 保存，长按热键说话得到语音回答（人工：用安装包完整走一遍）
- [x] AC-2 [自动·阻塞] 构建脚本产出 PyInstaller 目录产物与 Inno 安装包 `dist/installer/VoiceAssistant-Setup-0.1.0.exe`；包内含 exe、sounds 资源与使用说明；产物不含 `.env`、`config.json` 或密钥；安装脚本为当前用户安装、中文、卸载询问是否删除设置与日志且默认保留
- [x] AC-3 [自动·阻塞] 打包 exe 冒烟：用隔离配置目录启动安装目录中的 exe，数秒内写出「启动语音助手」「全局热键已监听」日志且进程存活，无缺失模块/异常退出
- [x] AC-4 [自动·阻塞] 本地脱敏日志：写入配置目录 `logs/voice-assistant.log`（`VOICE_ASSISTANT_LOG_DIR` 可覆盖），包含启动与操作记录，API Key 明文不出现在当前与轮转日志（含异常堆栈与 `%` 参数），按 1MB×3 轮转，目录不可写时降级不崩溃
- [x] AC-5 [自动·阻塞] 冻结资源与配置：冻结态 `sound_path` 指向打包内置 sounds；autostart 命令为带引号的 exe 路径；打包入口不依赖 `.venv`/仓库相对路径；`VOICE_ASSISTANT_CONFIG_DIR` 仍可重定向；使用说明覆盖安装、填 Key、热键、设置、开机自启、日志、卸载与手动清理、常见错误
- [x] AC-6 [人工·非阻塞] 托盘「打开日志文件夹」可打开日志目录，日志中文可读且不含 Key；再次启动同一 exe 只保留一个实例、开启自启后注册表指向安装目录 exe；卸载中文询问可选保留或删除设置日志（人工：过目日志，可顺带走卸载）

## §3 验收与边界
- 怎么验：自动项由 eo-test 闸门执行，证据写 test.md；implement 批末先自验记 implement.md；人工项照 acceptance.md 勾选
- 不通过：阻塞项不过禁止归档，回 implement 修；非阻塞项记 eo/backlog.md
- 必读约束：eo/handbook/constraints/{voice,ui,computer-use}.md、eo/handbook/deploy/local-dev.md；通用：comments、commit
- 写入范围：pyproject.toml、.gitignore、README.md、src/voice_assistant/、tests/、scripts/、packaging/、DESIGN.md、eo/docs/README.md、eo/docs/modules/、eo/handbook/、eo/changes/04-packaging-logs/

## §4 拆批
### Batch 1（日志与冻结适配）
- [x] TODO-1 本地脱敏文件日志：`logging_setup.py` 增加日志目录解析（`VOICE_ASSISTANT_LOG_DIR`/配置目录 `logs`/`%APPDATA%`）、`RotatingFileHandler`(1MB×3, UTF-8) + `RedactingFormatter`、保留 stderr、目录不可写降级、`setup_logging` 可重入替换（文件：src/voice_assistant/logging_setup.py、tests/test_logging_file.py；AC-4）
- [x] TODO-2 冻结资源与启动适配：冻结态资源根（`sys._MEIPASS`）解析 sounds、autostart 冻结命令、`.env` 查找兼容 exe 目录、PyInstaller 入口脚本（文件：src/voice_assistant/{config,audio,autostart}.py、scripts/pyinstaller_entry.py；AC-3、AC-5）
### Batch 2（打包、安装向导与日志入口）
- [x] TODO-3 托盘日志入口与使用说明：托盘菜单加「打开日志文件夹」（打开日志目录，失败只记 warning 不崩溃）；写根 `README.md` 与 `packaging/使用说明.txt`（安装、填 Key、热键、设置、自启、日志、卸载与清理、常见错误）；同步 docs/约束（文件：src/voice_assistant/app.py、README.md、packaging/使用说明.txt、eo/docs/、eo/handbook/；AC-5、AC-6）
- [x] TODO-4 PyInstaller 构建与冒烟：安装 PyInstaller，写 spec/构建脚本（windowed、收集 sounds 与 pynput/sounddevice/mss/pyautogui/pyperclip 等依赖），产出 `dist/VoiceAssistant/VoiceAssistant.exe`；写并运行 `scripts/smoke_frozen.py`（隔离配置目录、断言启动与热键日志）；检查产物不含 `.env`/config/密钥（文件：scripts/{build_dist,smoke_frozen}.py、packaging/voice_assistant.spec、pyproject.toml、.gitignore；AC-2、AC-3、AC-5）
- [x] TODO-5 Inno Setup 安装包：编写 `packaging/installer.iss`（中文语言文件/消息、当前用户安装、快捷方式、卸载询问是否删除设置日志并清理自启、可选任务）与 `scripts/build_installer.py` 调 ISCC 产出安装包（文件：packaging/installer.iss、packaging/languages/、scripts/build_installer.py；AC-2、AC-6）
### Batch 3（验证与文档）
- [x] TODO-6 自动化测试与文档回写：pytest 覆盖 AC-2 静态断言、AC-4、AC-5 与全量回归；更新 local-dev、约束与 docs 模块文档；写 acceptance.md 并保存安装包/日志证据（文件：tests/、scripts/、eo/docs/、eo/handbook/、eo/changes/04-packaging-logs/acceptance.md；AC-1~AC-6）

## §5 风险与开放问题
- 风险信号：命中「权限/安全边界」（日志脱敏、安装/卸载写注册表与用户目录、自启命令）→ 方案审查+测试+代码审查；命中「外部契约/构建工具链」（PyInstaller/Inno Setup 编译）→ 方案审查+测试；命中「不可逆操作」（卸载可选删除用户设置与 DPAPI Key）→ 方案审查+测试；命中「AC≥5/多模块/UI」→ 代码审查；jev 复判未执行
- OQ-1 本机 Inno Setup 只有英文语言包：优先补中文语言文件，不可得则用中文 `[Messages]` 覆盖关键页；安装包图标暂用现有绘制/默认，不新增美术资源
- OQ-2 PyInstaller 产物体积（预计数百 MB）、构建耗时与杀软误报无法在本机完全保证，需实际构建后记录体积与冒烟结果
- OQ-3 安装/卸载与开始菜单快捷方式需人工验收走一遍，自动测试只做脚本静态断言、ISCC 编译与安装目录 exe 冒烟
