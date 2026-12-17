---
id: settings-startup
seq: 3
title: 设置界面与开机自启
summary: 可录制热键、调音色音量的深色设置窗，密钥 DPAPI 加密持久化并支持开机自启与单实例
brief: 托盘右键打开设置窗，可改 DeepSeek API Key（DPAPI 加密保存）、音色、音效音量与任意录制热键，并开启开机自启；保存后立即生效并持久化，第二个实例自动退出。自动 176 项测试与人工验收均通过。
status: archived
type: feature
gates: [plan-review, test, code-review]
base_commit: 18e1f13
commits: [33f8dd0, 05ea6c9, 7aff769, b6e012e, de44c26, b0dd838, 73705b9]
created: 2026-12-18
---

# #3 设置界面与开机自启

## §1 解决什么问题
非开发者现在只能改 `.env` 才能换 Key、音色、音效音量与热键，程序也不会开机自启或防重复启动，出错提示不够具体；本 change 让这些都能在设置窗里完成并持久生效（M3 首个 change，日志与打包留 #4）。
已定：
- 设置窗采用方案 A「深色单列」（原型 eo/prototype/2026-12-18-settings/variant-a-dark.html，用户确认）
- 热键支持任意录制组合键：需至少一个 Ctrl/Alt/Shift 修饰键 + 一个主键，Esc 取消录制，与系统/软件冲突仅提示（用户确认）
- API Key 保存到当前用户配置目录，用 Windows DPAPI 加密存储（仅当前用户可解密），环境变量仍可覆盖（用户确认）
- 配置优先级：真实环境变量 > 用户配置文件 > 仓库 .env；配置目录默认 `%APPDATA%\VoiceAssistant`，可被测试/打包覆盖
- 技术实现沿用 Python 3.12 + PySide6；开机自启用 HKCU Run 注册表项，单实例用命名互斥量；M3 拆成 #3（本单）与 #4（日志、PyInstaller 打包、使用说明）（用户确认）

## §2 完成后我应该看到什么
- [x] AC-1 [人工·阻塞] 从托盘打开设置窗，填入 Key、选 tide、音量调 50%、录制新热键、开启开机自启并保存；重启助手后设置仍在且新热键能触发录音（人工：实际改设置并重启验证）
- [x] AC-2 [自动·阻塞] 保存写入用户配置 JSON，API Key 只以 DPAPI 密文出现、可解密还原；密文损坏时降级为未配置并记警告不崩溃；环境变量 > 用户配置 > .env 优先级成立
- [x] AC-3 [自动·阻塞] 热键规范化与校验：接受 Ctrl+Shift+Space、Ctrl+Alt+Space、Ctrl+Shift+F 等并统一格式，拒绝纯修饰键/无修饰键/Esc；设置窗录制框显示规范格式、Esc 取消录制，保存后热键监听改用新组合
- [x] AC-4 [自动·阻塞] 音色与音量生效：设置改为 tide 后 TTS 请求 voice_id 为 tide；音效按 0–100 缩放（0 静音、100 原样、越界夹紧），保存后无需重启即生效
- [x] AC-5 [自动·阻塞] 开机自启：开启写 HKCU Run 项（打包 exe 或开发态 pythonw -m voice_assistant），关闭删除；同名互斥量下第二个实例获取失败、退出后释放可再次获取
- [x] AC-6 [自动·阻塞] 错误提示：401/402/403/404/500 等映射为含原因与下一步的中文提示；设置窗保存时空白 Key（且无已有 Key）或非法热键给出错误提示且不保存
- [x] AC-7 [人工·非阻塞] 设置窗为深色单列、文字清晰可读、可正常聚焦输入；「取消」不保存改动；tide 音色与 50% 音效听感符合预期（人工：打开设置窗过目、取消一次并试听）

## §3 验收与边界
- 怎么验：自动项由 eo-test 闸门执行，证据写 test.md；implement 批末先自验记 implement.md；人工项照 acceptance.md 勾选
- 不通过：阻塞项不过禁止归档，回 implement 修；非阻塞项记 eo/backlog.md
- 必读约束：eo/handbook/constraints/ui.md、voice.md、computer-use.md；通用：comments、commit；DESIGN.md
- 写入范围：pyproject.toml、.env.example、src/voice_assistant/、tests/、scripts/、DESIGN.md、eo/docs/README.md、eo/docs/modules/、eo/handbook/constraints/{ui,voice}.md、eo/handbook/deploy/local-dev.md、eo/changes/03-settings-startup/

## §4 拆批
### Batch 1（配置、密钥与校验地基）
- [x] TODO-1 配置持久化与 DPAPI：用户配置目录与 config.json、DPAPI 加解密 API Key、优先级 环境变量>用户配置>.env（dotenv_values 不污染环境）、UserConfig 加载/保存与密文损坏降级（文件：src/voice_assistant/{config,dpapi}.py；AC-2）
- [x] TODO-2 热键配置与单实例：HotkeyTracker/GlobalHotkey 支持可配置组合、热键规范化/校验/格式化与 Qt 键映射、命名互斥量 SingleInstance（文件：src/voice_assistant/{hotkey,hotkey_config,single_instance}.py；AC-3、AC-5）
- [x] TODO-3 开机自启与错误提示：AutostartManager（HKCU Run 可注入注册表、冻结/开发命令）+ DeepSeek 401/402/403/404/500 等中文提示与下一步 hint（文件：src/voice_assistant/{autostart,deepseek}.py；AC-5、AC-6）
### Batch 2（设置界面与运行时生效）
- [x] TODO-4 设置窗（方案 A）：PySide6 深色单列 QDialog（API Key 密码框、音色下拉、音量滑块+试听、热键录制框、开机自启开关、保存/取消/校验提示）；theme.py 与 DESIGN.md 补设置窗 token（文件：src/voice_assistant/{settings_ui,theme}.py、DESIGN.md；AC-1、AC-3、AC-4、AC-6、AC-7）
- [x] TODO-5 托盘集成与热更新：保存后落盘并更新 client voice_id、音效音量缩放、重启 GlobalHotkey、写开机自启；托盘加「设置…」；启动接入单实例与用户配置（文件：src/voice_assistant/{app,audio,deepseek,pipeline}.py；AC-1、AC-3、AC-4、AC-5）
### Batch 3（验证与文档）
- [x] TODO-6 自动化测试与文档回写：pytest 覆盖 AC-2~AC-6 与 M1/M2 回归（DPAPI 真机往返、优先级、热键、自启假注册表、单实例、设置窗 offscreen、音色音量）；更新 DESIGN.md/ui.md/voice.md/local-dev.md/docs 与模块文档；写 acceptance.md 并采设置窗截图（文件：tests/、scripts/、DESIGN.md、eo/docs/、eo/handbook/、eo/changes/03-settings-startup/acceptance.md；AC-1~AC-7）

## §5 风险与开放问题
- 风险信号：命中「权限/安全边界」（DPAPI 密钥、注册表开机自启、任意热键录制）→ 方案审查+测试+代码审查；命中「外部契约」（DeepSeek 错误码映射）→ 方案审查；命中「AC≥5/多模块」与「UI」→ 代码审查；未命中「不可逆操作」。jev 复判未执行
- OQ-1 首次无用户配置时仍沿用 .env；在设置窗保存过 Key/设置后用户配置才覆盖 .env（测试需用临时配置目录隔离本机 .env）
- OQ-2 任意组合键可能与系统/输入法/其他软件冲突，程序无法探测，只做格式校验并提示
- OQ-3 开机自启命令随打包后的 exe 路径变化，#4 打包定稿后需重新验证并重开一次自启
