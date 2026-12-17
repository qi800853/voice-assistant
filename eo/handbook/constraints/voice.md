# 语音链路：热键、录音、音效与 DeepSeek 语音/对话参数

**何时读**：改全局热键、录音、音效、ASR/TTS/对话调用前。

## 参数
- 全局热键：`Ctrl+Shift+Space`，按下（长按）开始录音，松开结束；pynput 底层键盘监听 + `HotkeyTracker` 忽略自动重复，不依赖窗口焦点
- 音效：开始 `assets/sounds/voice-start.wav`（plinkfx `confirm`，0.729s，-20.0 LUFS）、结束 `assets/sounds/voice-end.wav`（plinkfx `drop`，0.102s，-20.1 LUFS），均通过 `check_sound`；由 `AudioPlayer.play_effect` 异步播放
- 录音：16 kHz、单声道、16 位 PCM WAV；短于 0.3 秒或 RMS < 100 判为无效；ASR 上限单次 ≤120 秒、≤8 MiB
- ASR：`POST https://api.deepseek.com/v1/tools/asr`，multipart `file` 字段，一次返回完整文本，不支持流式
- 对话：`POST https://api.deepseek.com/chat/completions`，模型 `deepseek-flash`，`thinking: {"type": "disabled"}` 关闭思考以降低延迟
- TTS：`POST https://api.deepseek.com/v1/tools/tts`，JSON `text`（≤10,000 计费字符）、`voice_id`（`stella` 默认 / `tide`）、`format: wav`；不支持调速与断点续传
- 环境变量：`DEEPSEEK_API_KEY`（必填）、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_TTS_VOICE`
- 带工具对话：`chat_with_tools` 走同一 `/chat/completions` 且同样 `thinking.type=disabled`；语音确认复用同一热键录音、ASR 与 TTS，确认语义见 `safety.is_confirmation` / `computer-use.md`
- 实现入口：`src/voice_assistant/{hotkey,audio,deepseek,conversation,pipeline}.py`

## 规则
- 松开热键立刻停录音、播结束音效并送 ASR——核心交互契约，延迟尽量压到最低
- 录音短于 0.3 秒或检测为静音时提示「说话时间太短」、不调 API——避免 400 与无谓计费
- TTS 播放期间再次按下热键必须立即停播（`stop_event` 在每个 50ms 分片检查）并开始新录音；用代际号丢弃旧轮次的晚到结果——这是打断朗读并防止旧回答覆盖新状态的唯一机制
- 音效异步播放不阻塞录音与请求流水线；结束音效在松键瞬间立刻响
- 429 / 503 / 504 与网络错误自动重试一次并给出用户可见提示，不静默失败
- 多轮上下文只保留最近 10 轮、仅内存保存、重启清空；会话历史只在回答生成后提交（电脑操作任务以任务 + 最终总结一轮入库）
- 电脑操作开启时首轮对话带 `computer_*` 工具；无工具调用则行为与 M1 完全一致；确认等待期间按热键只用于说「确认/其他」，不视为打断，操作执行中按热键才中止并开始新录音
- 密钥只从环境读取，禁止写入日志、错误弹窗或示例配置——日志经 `RedactingFormatter` 与 `redact()` 脱敏

## 门禁
- `tests/test_deepseek.py`、`tests/test_audio_hotkey.py`、`tests/test_pipeline.py` 覆盖重试、录音格式、状态流转与打断；review 按上面规则逐条核对
