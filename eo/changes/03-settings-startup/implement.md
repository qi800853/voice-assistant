# 实现记录 — #3 设置界面与开机自启

> 状态：完成（自验通过，待闸门）｜ 基线 1a7a720 ｜ 更新 2026-12-18

## 产物
| 模块 | 关键路径 | 说明 |
|---|---|---|
| 配置与 DPAPI | `src/voice_assistant/config.py`、`dpapi.py` | 用户配置 `%APPDATA%\VoiceAssistant\config.json`、DPAPI 加密 `api_key_enc`、环境变量>用户配置>.env（`dotenv_values` 不污染环境）、损坏降级、原子保存 |
| 热键与单实例 | `src/voice_assistant/hotkey_config.py`、`hotkey.py`、`single_instance.py` | 组合规范化/校验/展示，全键名映射与 `set_hotkey` 热重启，Windows 命名互斥量 |
| 自启与错误提示 | `src/voice_assistant/autostart.py`、`deepseek.py` | HKCU Run 读写与冻结/开发命令；401/402/403/404/500 中文原因与下一步 hint；`set_api_key`/`set_voice_id` |
| 音量缩放 | `src/voice_assistant/audio.py` | `apply_wav_volume` 0–100 夹紧；`AudioPlayer.set_effect_volume`（默认 60） |
| 设置窗 | `src/voice_assistant/settings_ui.py`、`theme.py`、`DESIGN.md` | 方案 A 深色单列无边框可拖动窗口：API Key 密码框（按来源占位/提示）、音色下拉、音量滑块+试听、热键录制框、开机自启开关、校验与错误提示 |
| 托盘与热更新 | `src/voice_assistant/app.py` | 托盘「设置…」打开前暂停热键、保存回调落盘并热更新 client/player/autostart、关闭后按新热键重启；启动接入单实例 |
| 测试与截图 | `tests/`（168 项）、`eo/changes/03-settings-startup/shots/3-settings.png`、`scripts/capture_settings_shot.py` | 新增 43 条测试；设置窗截图；真实启动冒烟 |

## 关键取舍
- DPAPI 绑定当前 Windows 用户；配置文件不出现明文 Key，保存无新 Key 时保留已有密文
- 配置优先级：真实环境变量 > 用户配置 > 仓库 `.env`；`.env` 改 `dotenv_values` 读取不写 `os.environ`，避免其压过用户配置
- 任意热键：至少一个 Ctrl/Alt/Shift + 一个主键，Esc 固定取消录制，主键支持字母/数字/空格/回车/Tab/方向键/F1–F12；Qt 录制与 pynput 监听共用 `hotkey_config` 规范化
- 设置窗打开时 `hotkey.stop()` 暂停全局监听，关闭后 `set_hotkey()` 按新组合重启（解决方案审查 P-1）
- 设置窗不支持清除已保存 Key、不暴露 base_url/model；第二个实例静默退出（仅日志）
- 更新两处既有测试预期：DeepSeek 401/500 新文案；`_keyboard_name` 现映射字母/数字/Esc（支持可配置热键）
- 待用户裁决：无

## 自验
| AC | 命令或操作 | 结果 |
|---|---|---|
| AC-2 | `pytest tests/test_settings.py -q` | ✅ DPAPI 往返、配置保存无明文、密文损坏降级、env>config>.env 优先级、`.env` 不污染环境 |
| AC-3 | `pytest tests/test_settings.py tests/test_settings_ui.py -q` | ✅ 规范化/格式化/非法组合拒绝、自定义组合追踪、录制框按键与 Esc 取消、保存后 `set_hotkey` 切换 |
| AC-4 | `pytest tests/test_settings.py -q` | ✅ `set_voice_id("tide")` 后 TTS 请求 `voice_id=tide`；`apply_wav_volume` 0/50/100/越界；`AudioPlayer` 音量夹紧 |
| AC-5 | `pytest tests/test_settings.py -q` | ✅ 自启假注册表开关/失败提示、冻结与开发命令；真实命名互斥量第二实例失败、释放后可再获取 |
| AC-6 | `pytest tests/test_settings.py tests/test_settings_ui.py -q` | ✅ 401/402/403/404/500 文案与 hint；设置窗空 Key/未完成录制/保存异常的错误提示且不关闭 |
| 设置窗截图 | `.venv/Scripts/python.exe scripts/capture_settings_shot.py` | ✅ `shots/3-settings.png`（465x838） |
| 启动冒烟 | 临时配置目录运行 `.venv/Scripts/python.exe -m voice_assistant` 3 秒 | ✅ 日志正常启动并监听 `ctrl+shift+space`，无异常 |
| 全量 | `.venv/Scripts/python.exe -m pytest -q` | ✅ 176 passed（含 M1/M2 回归） |
| AC-1/AC-7 | 人工验收（见 acceptance.md） | ⏳ 待用户验证 |

入口：`.venv/Scripts/python.exe -m voice_assistant`（托盘右键 →「设置…」）

## 偏离 change
- 无（既有测试仅随行为变化更新预期：401/500 提示文案、字母/数字键名映射）

## 修复回执
| 条目 | 修复位置 | 根因与修法 | 同层验证 |
|---|---|---|---|
| P-1 | `src/voice_assistant/app.py` `open_settings` | 打开设置窗前 `hotkey.stop()`，关闭/保存后 `hotkey.set_hotkey(runtime["hotkey"])` 重启，避免录制时误触旧热键 | `tests/test_settings.py::test_global_hotkey_can_switch_combo_without_real_listener` ✅ |
| W-1 | `src/voice_assistant/settings_ui.py` `HotkeyRecorderEdit`、`SettingsDialog.showEvent` | 验收反馈热键框按组合键无反应：显示时 `raise_()/activateWindow()`，鼠标/Tab/快捷键聚焦即进入录制，录制中接受 `ShortcutOverride` 防组合被吞并禁用输入法，修饰键/非法组合在框内就地提示 | `.venv/Scripts/python.exe -m pytest -q` ✅ 176 passed（新增 `test_hotkey_recorder_focus_and_shortcut_override`） |
