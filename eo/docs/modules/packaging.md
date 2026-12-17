# 模块：本地日志与打包分发

## 怎么工作
- `logging_setup.py`：`resolve_log_dir()` 依次取显式 `log_dir`、环境变量 `VOICE_ASSISTANT_LOG_DIR`、配置目录下 `logs/`、`%APPDATA%\VoiceAssistant\logs`。`setup_logging()` 每次重建 `voice_assistant` logger 的 handler：`stderr` 非空时加带 `RedactingFormatter` 的 StreamHandler；`file_logging=True` 时再加 `RotatingFileHandler(logs/voice-assistant.log, maxBytes=1MB, backupCount=3, encoding="utf-8")`，同一 `RedactingFormatter` 对 `%` 参数、异常堆栈与消息统一脱敏；目录不可写时降级为仅 stderr 或 `NullHandler`，不抛异常；多次调用不重复挂 handler。
- `config.py`：`resource_root()` 在冻结态返回 `sys._MEIPASS`、源码态返回仓库根；`_env_file_candidates()` 源码态查 `cwd/.env` 与仓库根 `.env`，冻结态查 `cwd/.env` 与 `exe` 同目录 `.env`。`audio.sound_path()` 每次经 `resource_root()/assets/sounds` 解析，打包后指向 `_internal/assets/sounds`。
- `scripts/pyinstaller_entry.py` + `packaging/voice_assistant.spec`：PyInstaller 6 windowed 目录构建（`console=False`），收集 `assets/sounds`、`_sounddevice_data`、`pynput`/`pyautogui`/`mss`/`pyperclip` 子模块；输出 `dist/VoiceAssistant/VoiceAssistant.exe` 与 `_internal/`。`scripts/build_dist.py` 运行 PyInstaller、复制 `packaging/使用说明.txt`、校验 exe、音效、使用说明与禁止文件（`.env*`、`config.json`、`*.key`）。
- `scripts/smoke_frozen.py`：在临时配置目录（`VOICE_ASSISTANT_CONFIG_DIR`）下以该目录为 cwd 启动打包 exe，轮询 `logs/voice-assistant.log` 出现「启动语音助手」与「全局热键已监听」，且进程存活即通过，随后终止并清理。
- `packaging/installer.iss` + `scripts/build_installer.py`：Inno Setup 6（本机 6.2.0）脚本，UTF-8 BOM；`PrivilegesRequired=lowest`、`DefaultDirName={localappdata}\Programs\VoiceAssistant`；加载随仓 `packaging/languages/ChineseSimplified.isl` 中文向导；创建开始菜单/可选桌面快捷方式、安装后可选启动；`[Code] InitializeUninstall()` 删除 HKCU Run `VoiceAssistant` 自启值，交互式卸载用中文 MsgBox 询问是否删除 `%APPDATA%\VoiceAssistant`（默认「否」保留），静默卸载（`UninstallSilent`）不弹窗并保留；输出 `dist/installer/VoiceAssistant-Setup-0.1.0.exe`。
- `app.py open_log_folder()`：托盘菜单「打开日志文件夹」创建并 `os.startfile` 打开日志目录，失败只记 warning。

## 为什么这样
- 用户选择了安装向导（Inno Setup）、托盘日志入口与中文界面；本机已装 Inno Setup 6.2.0，故中文语言文件随仓提交并在编译时引用，避免构建依赖外网。
- windowed exe 无终端 stderr，本地轮转文件日志是排障唯一入口；复用 `RedactingFormatter` 保证新增文件日志与旧日志同样脱敏。
- PyInstaller onedir 避免单文件每次启动解压；`console=False` 避免黑框，资源经 `_MEIPASS` 解析。
- 安装器当前用户安装无需管理员；卸载默认保留用户配置避免误删 DPAPI Key，静默卸载不阻塞（方案审查 P-1）。

## 取舍
- 安装向导中文语言文件来自 Inno Setup 6.5 版本，在 6.2.0 下少数新增下载/校验错误文案回退默认语言并产生编译警告，正常安装页面均为中文（方案审查 P-2 的回退由仓库随带语言文件保障，无网络也能编译）。
- 日志固定 1MB×3 不提供界面调参；日志不记录截图内容与对话正文，仅记录状态、动作与错误。
- 不签名安装包/exe：首次运行可能有 SmartScreen 提示；未做自动更新与代码签名。
- `dist/`、`build/` 不入库，安装包与目录产物需本地按脚本重建；版本号在 `pyproject.toml`、spec、`installer.iss` 中同步维护。

## 会在哪里坏
- 打包 exe 启动失败且日志目录未创建：检查 `%APPDATA%` 可写与杀软拦截；`smoke_frozen.py` 可定位是否卡在缺失模块。
- 冻结态找不到音效：spec 未包含 `assets/sounds` 或 `_MEIPASS` 结构变化，`sound_path` 会指向不存在文件，音效播放只记 warning 不影响主链路。
- 多个实例同时运行会让安装/卸载文件占用；单实例互斥量下第二个 exe 启动会直接退出（日志「语音助手已在运行」）。
- 卸载时选择「是」会删除 `%APPDATA%\VoiceAssistant`（含 DPAPI 密文 Key 与日志），不可恢复；自定义配置目录 `VOICE_ASSISTANT_CONFIG_DIR` 不会被卸载器清理，需手动删除。
- 安装目录被移动或从开发态 `pythonw.exe` 切到安装 exe 后，需在设置里重新保存一次「开机自动启动」以刷新注册表命令。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
