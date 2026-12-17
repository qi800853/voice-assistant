# 代码审查 — #4 本地脱敏日志与安装包分发
> 结论：有保留通过（P1 1）｜ 基线 faf2753..fee2972（含 [packaging-logs] 提交至 fee2972）｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 根因 | 状态 |
|---|---|---|---|---|---|
| R-1 | P1 | 安装/卸载脚本未检测正在运行的语音助手：程序未退出时升级或卸载可能因 exe/_internal 文件占用失败、提示重启或残留文件 | `packaging/installer.iss` `[Setup]` | implementation | open |

## AC 覆盖
| AC | 结果 | 依据 |
|---|---|---|
| AC-1 | ⚠️ 待人工 | 安装包、目录产物、README 已生成；真实安装→填 Key→语音问答验收见 acceptance.md |
| AC-2 | ✅ | `dist/VoiceAssistant`（163.0 MiB）与 `dist/installer/VoiceAssistant-Setup-0.1.0.exe`（46.2 MiB）实际构建成功；`tests/test_packaging.py`、`tests/test_packaging_edges.py` 静态断言当前用户/中文/卸载询问/默认保留/清理自启/BOM；`validate_dist` 拒绝 `.env*`、`config.json`、`.key` |
| AC-3 | ✅ | `scripts/smoke_frozen.py` PASS（隔离配置目录、cwd 为空目录、清除环境 Key，日志写出「启动语音助手」「全局热键已监听」且进程存活）；pytest 中 `test_frozen_smoke_if_dist_built` 实测通过 |
| AC-4 | ✅ | `tests/test_logging_file.py`、`tests/test_packaging_edges.py`：本地文件脱敏（堆栈/`%`/`sk-` 兜底）、UTF-8、环境与配置目录覆盖、轮转、不可写降级、无 stderr 仍写文件、可重入与切换目录 |
| AC-5 | ✅ | 冻结 `resource_root`/`sound_path`、exe 旁 `.env`、构建脚本无 `.venv`/仓库硬编码、README 与 `使用说明.txt` 关键词覆盖检查 |
| AC-6 | ⚠️ 待人工 | `open_log_folder` 成功与失败单测；托盘入口、单实例/自启刷新、卸载选择与保留见 acceptance.md |

## 硬约束核对
- 红线「密钥不进代码/日志/提交」：✅ 文件日志与 stderr 共用 `RedactingFormatter`；README/使用说明无真实密钥；构建产物校验无 `.env`/`config.json`/`.key`；仓库扫描无明文
- 红线「只用 DeepSeek 官方 API」：✅ 本 change 未新增外部服务调用
- 红线「热键契约与开始/结束音效」：✅ 打包包含 `assets/sounds`，冻结态 `sound_path` 指向 `_internal/assets/sounds`；热键默认与配置逻辑未变
- voice/ui/computer-use 约束：✅ 托盘新增「打开日志文件夹」；安装向导中文/当前用户/卸载流程符合已定；日志脱敏规则沿用
- 通用 comments：✅ 新增代码无流程溯源注释；commit：✅ 均带 `[packaging-logs]` 前缀

## 试过的攻击面
- 日志：密钥出现在消息/`%` 参数/异常堆栈/未登记 `sk-` 串、目录不可写、无 stderr（windowed）、连续写入轮转、重复 `setup_logging`、切换日志目录、`VOICE_ASSISTANT_LOG_DIR`/配置目录覆盖
- 打包：冻结 `_MEIPASS` 资源解析、exe 旁 `.env`、无 `.env` 无 Key 的全新环境启动、windowed 无控制台、隐藏依赖收集（sounddevice PortAudio DLL、pynput/pyautogui/mss/pyperclip）、产物禁止文件扫描
- 安装/卸载：中文语言文件与 BOM、Inno 6.2 架构标识 `x64`、当前用户无管理员、卸载删自启、交互默认保留（`MB_DEFBUTTON2`）、静默卸载不阻塞（`UninstallSilent`）、删除/保留配置路径
- 安全与文档：README/使用说明不含真实 Key、安装包不含用户配置、日志路径与手动清理一致
- 未发现 P0

## 非阻塞观察
- P2 打包冒烟只验证启动、热键监听与本地日志，未在冻结环境实际调用录音/播放/键鼠依赖；建议人工验收时在安装版至少试一次语音问答，必要时在 `smoke_frozen` 增加模块导入自检（去向：记入 eo/backlog.md）
- P2 Inno Setup 6.2 对 6.5 中文语言文件中少量新增错误文案回退默认语言并产生编译警告，正常安装/卸载页面仍为中文（去向：记入 eo/backlog.md）
- P2 exe 与安装包未做代码签名，SmartScreen 可能提示；未提供自动更新（去向：记入 eo/backlog.md）
- P2 卸载选「是」只删除默认 `%APPDATA%\VoiceAssistant`，不会清理自定义 `VOICE_ASSISTANT_CONFIG_DIR` 目录（说明已提示手动清理）（去向：记入 eo/backlog.md）
