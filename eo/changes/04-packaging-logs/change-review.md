# 方案审查 — #4 本地脱敏日志与安装包分发
> 结论：可进入 implement（P0 0 / P1 2）｜ 基线 faf2753 ｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 状态 | 处置（修订方填） |
|---|---|---|---|---|---|
| P-1 | P1 | 卸载询问只考虑了交互式卸载：静默卸载（`/SILENT`）或被更新流程调用时弹窗会阻塞，未约定默认行为 | §4 TODO-5 / 安装向导卸载逻辑 | open | 建议用 Inno Setup 的 `UninstallSilent` 判断，静默时默认保留配置与日志且不弹窗，交互式才询问；不改 AC |
| P-2 | P1 | 中文界面依赖外部语言文件（本机仅 English.isl），若构建机下载不到语言文件会直接编译失败，未定义回退 | §4 TODO-5 / OQ-1 | open | 建议构建脚本优先使用随仓 `packaging/languages/ChineseSimplified.isl`；缺失时用 `.iss` 内 `[Messages]` 中文覆盖关键页并在构建日志说明回退，保证无网络也能出包 |

## 前提核验
| 断言 | 基线 | 证据 | 判定 |
|---|---|---|---|
| 本机已装 Inno Setup 6 且 `ISCC.exe` 可调用 | HEAD faf2753 环境探测 | `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` 可运行（Inno Setup 6 命令行编译器）；`Languages/` 仅 `English.isl` | 成立 |
| PyInstaller 尚未安装，可用 uv 安装 | HEAD faf2753 环境探测 | `.venv/Scripts/python.exe -m PyInstaller --version` → `No module named PyInstaller`；uv/网络可用（M1–M3 安装依赖成功） | 成立 |
| 当前无根 README.md，只有 DESIGN.md/AGENTS.md | HEAD faf2753 | 仓库根无 `README.md`；待新建用户向说明 | 成立 |
| 现有日志只写 stderr、无文件 handler | HEAD faf2753 | `src/voice_assistant/logging_setup.py` `setup_logging` 仅 `StreamHandler` | 成立 |
| 冻结态资源路径未适配（`project_root()` 依赖源文件层级） | HEAD faf2753 | `config.py: project_root()`、`audio.py: SOUNDS_DIR = project_root()/assets/sounds` | 成立 |
| 现有自启项指向开发 pythonw，安装后需切换 | 本机注册表探测 | `HKCU\...\Run\VoiceAssistant` = `"C:\语音助手\.venv\Scripts\pythonw.exe" -m voice_assistant` | 成立 |
| M3 剩余两个出口由 #4 认领 | HEAD 工作区 | `eo/docs/milestones.md` M3 出口「本地脱敏日志」「打包分发与使用说明」均带（#4） | 成立 |

## 试过的攻击面
- 安全：日志写 Key/异常堆栈/% 参数 → 全部经 `RedactingFormatter` 覆盖并落盘前脱敏；安装包不得含 `.env`/config/密钥；卸载删除配置为可选项且默认保留
- 卸载与自启：静默卸载阻塞弹窗（发现 P-1）；卸载后残留 Run 注册表项指向已删 exe；重装/升级覆盖目录时配置保留
- 打包运行：冻结态找不到 sounds（`_MEIPASS`/`_internal`）、缺 hidden imports（pynput/sounddevice/mss/pyautogui/pyperclip/PySide6 插件）、入口依赖 venv 相对路径、windowed 模式无 stderr 时日志是否仍落盘
- 日志健壮性：配置目录不可写、连续写入触发 1MB×3 轮转、多次 `setup_logging` 重复挂 handler、日志文件里出现中文编码
- 安装器：中文语言文件缺失（发现 P-2）、仅英文默认消息、当前用户安装无管理员权限、开始菜单快捷方式与卸载项
- 粒度：change.md 55 行（≤60）、TODO 6 条（≤10）、OQ 3 条（≤3）；AC-1 聚焦安装→填 Key→语音主链路，单实例/自启/卸载移到人工非阻塞 AC-6
- 未发现 P0：AC 可验收、映射完整、外部前提已实测、无占位词
