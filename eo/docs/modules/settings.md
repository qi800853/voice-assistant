# 模块：设置与启动

## 怎么工作
- `config.py`：`load_settings()` 在未传 env 时按「真实环境变量 > 用户配置 > 仓库 `.env`」合并配置；`.env` 用 `dotenv_values` 读取不污染 `os.environ`；用户配置目录默认 `%APPDATA%\VoiceAssistant`，可被 `VOICE_ASSISTANT_CONFIG_DIR` 或参数覆盖。`save_user_config()` 原子写入 `config.json`（写临时文件后 `os.replace`），保存时若未提供新 Key 则沿用已有 `api_key_enc`。
- `dpapi.py`：`protect_text`/`unprotect_text` 经 ctypes 调 `CryptProtectData`/`CryptUnprotectData`（`CRYPTPROTECT_UI_FORBIDDEN`，当前 Windows 用户绑定）；密文 base64 存入 `api_key_enc`，配置文件中不出现明文 Key。
- `hotkey_config.py`：`parse_hotkey` 要求至少一个 Ctrl/Alt/Shift 修饰键 + 一个主键（字母/数字/空格/回车/Tab/方向键/F1–F12 等），拒绝 Esc 与纯修饰键；`normalize_hotkey` 固定顺序 `ctrl+alt+shift+主键`；`format_hotkey` 生成 `Ctrl + Shift + Space` 展示格式。`hotkey.py` 的 `HotkeyTracker`/`GlobalHotkey` 按配置组合判定，`_keyboard_name` 支持字母/数字/功能键/方向键等并兼容 pynput 枚举键的 `value.vk`；`GlobalHotkey.set_hotkey` 停止旧监听并按新组合重建。
- `settings_ui.py`：`HotkeyRecorderEdit` 点击进入录制，按 Esc 取消，按组合键即时校验并显示规范格式，非法键发 `invalid` 信号；`SettingsDialog` 为方案 A 深色单列无边框可拖动窗口，字段为 API Key 密码框（占位符随来源变化）、音色下拉（stella/tide）、音效音量滑块 0–100 + 试听、热键录制框、开机自启开关、保存/取消与错误提示；保存前校验热键录制已完成、空白 Key 且无已有 Key 时拒绝；回调 `on_save(SettingsFormData)` 抛错时在窗内显示错误不关闭。
- `app.py`：托盘菜单「设置…」打开设置窗前调用 `hotkey.stop()` 暂停旧监听，保存回调里 `autostart.set_enabled()`、`save_user_config()`、更新 `DeepSeekClient` 的 Key/voice、`AudioPlayer.set_effect_volume`，关闭后用新热键 `hotkey.set_hotkey()` 重启监听；试听用临时 `AudioPlayer(effect_volume=percent)` 播放开始音效。启动时先 `SingleInstance.acquire()`，失败记日志并直接返回 0。
- `autostart.py`：`AutostartManager` 读写 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 下 `VoiceAssistant` 值；`default_launch_command` 冻结态为 `"<exe>"`，开发态优先同目录 `pythonw.exe -m voice_assistant`。
- `single_instance.py`：`CreateMutexW("Local\\VoiceAssistantSingleInstance")`，已存在（`ERROR_ALREADY_EXISTS`）判重复，`release` 关闭句柄。
- `deepseek.py`：`_status_message`/`_status_hint` 把 401/402/403/404/500 映射为带下一步的中文提示；`set_api_key`/`set_voice_id` 供热更新。

## 为什么这样
- 用户要求任意录制热键：用 pynput 全键名映射 + 规范化组合实现；Esc 固定保留给取消录制。
- 用户要求 DPAPI 加密存用户配置：Windows 原生、绑定当前用户、无需主密码；密文损坏时降级未配置而不是崩溃。
- 配置优先级让非开发者设置窗保存的 Key 能覆盖仓库 `.env`，同时保留环境变量作为部署级最高优先级；用 `dotenv_values` 避免 `.env` 被误当成环境变量。
- 设置窗采用方案 A 以延续 HUD 视觉语言；打开期间暂停全局热键避免录制时旧热键触发录音。
- 开机自启用 HKCU Run 无需管理员权限；单实例用命名互斥量在创建 QApplication 前拦截。

## 取舍
- 不支持在设置窗中清除已保存 Key（只能覆盖；需要清除时手动删 `config.json` 或改用环境变量）。
- 设置窗不暴露 `base_url`/`model`（仍由 `.env`/环境变量配置），M3 聚焦普通用户高频项。
- 任意热键可能与系统/输入法/其它软件冲突，程序无法探测；仅格式校验并给提示。
- 第二个实例启动后静默退出（仅日志），不唤醒已有实例窗口。
- 开机自启命令固化写入注册表；若移动 exe/虚拟环境路径，需在设置里重新保存一次开启状态。

## 会在哪里坏
- DPAPI 解密失败（换 Windows 账户、配置被改坏）→ 记 warning 并按未配置处理，启动 HUD 提示缺 Key。
- 注册表写入被安全软件/策略阻止 → `AutostartError` 显示在设置窗错误区，配置与运行时不生效但应用不崩溃。
- 热键框录制中按 Esc 取消恢复旧热键；未结束录制点保存会被校验拦下。
- 设置窗打开期间全局热键暂停；若关闭时新热键注册失败会记录错误并在 HUD 显示「热键监听启动失败」。
- 旧 `.env` 有 Key 而用户在设置窗保存了新 Key 后，用户配置优先；想恢复 `.env` 需删 `config.json`。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
