# 测试报告 — #4 本地脱敏日志与安装包分发
> 结论：通过（P0 0）｜ 基线 3033276 ｜ 更新 2026-12-18

| ID | 级别 | 失败现象 | 位置 | 状态 |
|---|---|---|---|---|
| — | — | 无失败项 | — | — |

## 补缺摘要
- 新增 3 个测试文件共 21 条（总 198 条）：
  - `tests/test_logging_file.py`（7）：日志写到本地文件并脱敏（异常堆栈、`%` 参数、未登记 `sk-` 兜底）、UTF-8 中文、`VOICE_ASSISTANT_LOG_DIR`/配置目录/log_dir 参数覆盖、1MB×3 轮转（小阈值验证仅保留 2 个文件）、目录不可写降级、无 stderr 仍写文件、`setup_logging` 可重入不重复 handler
  - `tests/test_packaging.py`（7）：冻结 `resource_root`/`sound_path`、exe 旁 `.env` 读取且不污染 `os.environ`、`validate_dist` 检出 `.env`/`config.json`/`.key`/缺 exe/音效/使用说明、安装脚本与说明静态断言、构建脚本无 `.venv`/仓库路径、`open_log_folder` 成功与失败降级、打包 exe 冒烟（dist 存在时）
  - `tests/test_packaging_edges.py`（7）：`log_dir` 参数优先于环境变量、切换日志目录关闭旧 handler、源码 `resource_root`、`installer.iss` 含 UTF-8 BOM 与 x64 架构、`validate_dist` 检出 `.env.local` 与缺失项、`smoke_frozen` 缺 exe 返回 FAIL、`ISCC_PATH` 环境覆盖
- 既有 176 条用例回归通过，断言真实、无硬编码特判与流程溯源注释
- 执行命令：`.venv/Scripts/python.exe -m pytest -q` → `198 passed`
- 构建验证：`scripts/build_dist.py` → `dist/VoiceAssistant` 163.0 MiB PASS；`scripts/build_installer.py` → `dist/installer/VoiceAssistant-Setup-0.1.0.exe` 46.2 MiB PASS（Inno Setup 6.2.0 编译成功，6.5 语言包少量新消息回退默认并警告）；`scripts/smoke_frozen.py` → PASS（隔离配置目录写出启动/热键日志、进程存活）
- AC 覆盖：AC-2~AC-5 自动覆盖；AC-1、AC-6 为人工项（见 acceptance.md）
