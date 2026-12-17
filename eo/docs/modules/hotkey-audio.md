# 模块：热键与录音

## 怎么工作
- `src/voice_assistant/hotkey.py`：`GlobalHotkey` 用 pynput 的底层 `keyboard.Listener` 监听全局按键，`_keyboard_name` 归一左右 Ctrl/Alt/Shift、空格/回车/Tab/方向键/字母/数字/F1–F12 等键名；`HotkeyTracker` 按 `hotkey_config.py` 解析出的组合（默认 `ctrl+shift+space`）维护已按下的键集合，集合齐全且未激活时触发一次 `on_press`（自动重复不会重复触发），任一组合键松开即 `on_release`。`GlobalHotkey.set_hotkey()` 停旧监听按新组合重建。
- `src/voice_assistant/audio.py`：`Recorder` 打开 16 kHz / 单声道 / 16 位 `sounddevice.InputStream`，回调把 PCM 字节追加到列表；`stop()` 关闭流、计算时长与 RMS 并封装成带 WAV 头的 `Recording`。有效音频判定：时长 ≥ 0.3 秒且 RMS ≥ 100。
- `AudioPlayer.play_wav` 解码 WAV（只接受 16 位 PCM），按 50 ms 分片写入 `sounddevice.OutputStream`，每片前检查 `stop_event`，被打断返回 `False`；`play_effect` 在守护线程里把 `assets/sounds/voice-start.wav`、`voice-end.wav` 按 `effect_volume`（0–100，默认 60）经 `apply_wav_volume` 缩放样本后播放，`set_effect_volume` 供热更新。

## 为什么这样
- 用全局键盘钩子而不是窗口级快捷键：热键不依赖焦点，用户在任意应用里长按都能触发。
- 把热键判定抽成纯 `HotkeyTracker`：不需要真实键盘即可单测组合键、重复键与松开逻辑。
- 分片播放 + `stop_event`：满足「播报中再按热键立即停播」的交互契约（约 50 ms 内响应）。
- 热键可配置（M3 #3）：组合解析/规范化放在 `hotkey_config.py` 供设置窗与监听器共用；音效音量缩放只作用于提示音，不影响 TTS 朗读音量。
- 异步播放音效：音效不阻塞录音启动与请求流水线。

## 取舍
- 固定 16 kHz 单声道 WAV：上传体积小、满足 ASR 要求；没有回声消除与流式识别。
- 音效线程与 TTS 播放可能短暂重叠，不另设混音器。
- 不自动限制最长录音时长，超过 120 秒由 ASR 返回 413 并转成可读提示。
- 按下与松开是两个独立事件，不提供按键取消录音的额外手势。
- 任意组合键可能与系统/输入法/其它软件冲突，程序无法探测；Esc 保留给设置窗取消录制，不能作为热键主键。

## 会在哪里坏
- 前台窗口是管理员权限时，Windows UIPI 会挡住非提权进程的全局键盘钩子 → 热键不响应（未兜底，桌面端提权运行可解）。
- 同时按住左右两个 Ctrl 时归一成同一个 `ctrl`，松开其中一个会提前结束录音（未兜底）。
- 麦克风缺失或被占用 → `Recorder.start` 抛 `AudioError`，由管线显示「无法访问麦克风，请检查录音设备」。
- TTS 若返回非 16 位 WAV → `decode_wav` 抛「音频格式不支持」；输出设备异常 → `AudioError`「无法播放音频，请检查音频输出设备」。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
