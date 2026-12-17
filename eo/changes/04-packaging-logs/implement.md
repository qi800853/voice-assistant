# 实现记录 — #4 本地脱敏日志与安装包分发

> 状态：完成（自验通过，待闸门）｜ 基线 d035504 ｜ 更新 2026-12-18

## 产物
| 模块 | 关键路径 | 说明 |
|---|---|---|
| 本地脱敏日志 | `src/voice_assistant/logging_setup.py` | 日志目录解析（`VOICE_ASSISTANT_LOG_DIR`/配置目录 `logs`/`%APPDATA%`）、1MB×3 UTF-8 轮转、`RedactingFormatter` 覆盖文件与 stderr、目录不可写降级、可重入重建 handler |
| 冻结适配 | `src/voice_assistant/{config,audio}.py` | `resource_root()`（`sys._MEIPASS`）解析打包音效；冻结态 `.env` 查找增加 exe 同目录 + cwd；`autostart` 冻结命令已支持 |
| 托盘日志入口 | `src/voice_assistant/app.py` | 托盘「打开日志文件夹」（`open_log_folder`，失败只记 warning 不崩溃） |
| 打包入口与构建 | `scripts/pyinstaller_entry.py`、`packaging/voice_assistant.spec`、`scripts/build_dist.py` | windowed 目录产物；收集 sounds、`_sounddevice_data`、pynput/pyautogui/mss/pyperclip；复制使用说明；校验禁止文件 |
| 冒烟脚本 | `scripts/smoke_frozen.py` | 临时配置目录 + cwd 启动打包 exe，断言日志出现启动与热键监听且进程存活 |
| 安装向导 | `packaging/installer.iss`、`packaging/languages/ChineseSimplified.isl`、`scripts/build_installer.py` | Inno Setup 6.2 编译；中文向导；当前用户安装 `%LOCALAPPDATA%\Programs\VoiceAssistant`；快捷方式；卸载删除自启并按交互/静默询问是否删设置日志；调用 ISCC 自动查找路径 |
| 使用说明与文档 | `README.md`、`packaging/使用说明.txt`、`eo/docs/modules/{packaging,config}.md`、`eo/docs/README.md`、约束与 local-dev | 安装、填 Key、热键、设置、自启、日志、卸载清理、常见错误、构建命令 |
| 测试 | `tests/test_logging_file.py`、`tests/test_packaging.py`、全量 191 项 | 覆盖日志脱敏/轮转/降级、冻结资源/环境、构建校验、安装脚本静态断言、README/说明、打开日志目录、打包 exe 冒烟 |

## 关键取舍
- 打包用 PyInstaller onedir（163.0 MiB）+ windowed 无黑框；`console=False` 下无 stderr，本地文件日志成为排障主通道，已用 `sys.stderr is None` 分支验证
- 安装包用本机 Inno Setup 6.2 编译（中文语言文件来自官方 6.5 语言包）：6.2 下少数新增下载/校验错误文案回退默认语言并产生编译警告，关键安装/卸载页面为中文；语言文件随仓提交，离线可编译
- 安装仅当前用户（`PrivilegesRequired=lowest`）；卸载 `InitializeUninstall` 先删 HKCU Run 自启值，交互式中文询问是否删除 `%APPDATA%\VoiceAssistant` 且默认「否」（`MB_DEFBUTTON2`），静默卸载 `UninstallSilent` 不弹窗直接保留（方案审查 P-1）
- 打包冒烟使用隔离配置目录且清掉环境 Key，验证无需 `.env` 也能启动并写本地日志
- 安装包/目录产物不入库（`dist/`、`build/` 已 gitignore）；版本号 0.1.0 在 `pyproject.toml`、spec 与 `installer.iss` 同步
- 待用户裁决：无

## 自验
| AC | 命令或操作 | 结果 |
|---|---|---|
| AC-2 | `scripts/build_dist.py` + `scripts/build_installer.py`；`pytest tests/test_packaging.py -q` | ✅ 产出 `dist/VoiceAssistant/VoiceAssistant.exe`（163.0 MiB）与 `dist/installer/VoiceAssistant-Setup-0.1.0.exe`（46.2 MiB）；静态断言安装脚本中文/当前用户/卸载询问/自启清理；产物校验无 `.env`/config/密钥 |
| AC-3 | `.venv/Scripts/python.exe scripts/smoke_frozen.py` | ✅ 打包 exe 隔离目录启动，日志写出「启动语音助手」「全局热键已监听」且进程存活 |
| AC-4 | `pytest tests/test_logging_file.py -q` | ✅ 7 passed：脱敏（含异常堆栈/% 参数）、1MB×3 轮转、环境覆盖、无 stderr 写文件、不可写降级、可重入 |
| AC-5 | `pytest tests/test_packaging.py tests/test_config_logging.py -q` | ✅ 冻结 `resource_root`/`sound_path`、exe 旁 `.env`、构建校验、README 与使用说明覆盖检查、构建脚本无 venv/仓库硬编码 |
| AC-6 | 人工验收（见 acceptance.md） | ⏳ 待用户验证托盘日志入口、单实例/安装后自启切换与卸载选择 |
| 全量 | `.venv/Scripts/python.exe -m pytest -q` | ✅ 191 passed（含 M1–M3 回归与打包 exe 冒烟） |
| AC-1 | 人工验收（见 acceptance.md） | ⏳ 待用户用安装包完整走一遍 |

入口：运行 `dist/installer/VoiceAssistant-Setup-0.1.0.exe` 安装；或 `.venv/Scripts/python.exe -m voice_assistant`

## 偏离 change
- 无（`tests/conftest.py` 改为 `file_logging=False` 避免测试污染真实本地日志目录；`setup_logging` 由"只挂一次"改为每次重建 handler 以支持重入与文件日志）

## 修复回执
| 条目 | 修复位置 | 根因与修法 | 同层验证 |
|---|---|---|---|
| P-1 | `packaging/installer.iss` `InitializeUninstall` | 交互式卸载询问删除/保留（默认保留）；`UninstallSilent` 静默卸载不弹窗直接保留 | `tests/test_packaging.py::test_installer_script_is_chinese_per_user_and_prompts_on_uninstall` ✅ |
| P-2 | `packaging/languages/ChineseSimplified.isl`、`scripts/build_installer.py` | 中文语言文件随仓提交（离线可用）；缺失时构建脚本明确报错而非静默编译英文包 | ISCC 编译成功，191 passed ✅ |
| W-1 | `packaging/languages/ChineseSimplified.isl`、`packaging/使用说明.txt`、`tests/test_packaging_edges.py` | 验收反馈安装向导中文乱码：语言文件与使用说明均为 UTF-8 无 BOM，Inno Setup 6.2 按系统 GBK 解析；补 UTF-8 BOM 后重新编译并加编码断言 | `pytest tests/test_packaging.py tests/test_packaging_edges.py -q` ✅ 15 passed；产物中「安装」以 UTF-16 正确编码、无乱码字节 |
