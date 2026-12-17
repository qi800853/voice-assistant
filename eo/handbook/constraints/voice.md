# 语音链路：热键、录音、音效与 DeepSeek 语音/对话参数

**何时读**：改全局热键、录音、音效、ASR/TTS/对话调用前。

## 参数
- 全局热键：`Ctrl+Shift+Space`，按下（长按）开始录音，松开结束；由底层键盘钩子监听，不依赖窗口焦点，需忽略 Windows 按键自动重复
- 音效：开始、结束各一个，来源 plinkfx MCP（`render_sound`），目标路径 `assets/sounds/voice-start.wav`、`assets/sounds/voice-end.wav`（尚未生成，M1 落地）
- 录音：单声道 16 位 PCM WAV（16 kHz 或 24 kHz），上限供 ASR 约束：单次 ≤120 秒、≤8 MiB
- ASR：`POST https://api.deepseek.com/v1/tools/asr`，multipart `file` 字段，一次请求返回完整文本，不支持流式
- 对话：OpenAI 兼容接口，Base URL `https://api.deepseek.com`，模型 `deepseek-flash`
- TTS：`POST https://api.deepseek.com/v1/tools/tts`，JSON `text`（≤10,000 计费字符）、`voice_id`（`stella` 默认 / `tide`）、`format`（`wav` 默认 / `pcm` 24 kHz 16 位单声道）；不支持调速与断点续传
- 密钥：环境变量 `DEEPSEEK_API_KEY`（可放本机 `.env`，不入库）

## 规则
- 松开热键立刻停录音、播结束音效并送 ASR——核心交互契约，延迟尽量压到最低
- 录音短于 0.3 秒或检测为静音时直接提示、不调 API——避免 400 与无谓计费
- TTS 播放期间再次按下热键必须立即停播并开始新录音——这是用户打断助手朗读的唯一方式
- 音效播放不阻塞录音与请求流水线；结束音效在松键瞬间立刻响
- 429 / 503 / 504 等错误重试一次并给出用户可见提示，不静默失败
- 密钥只从环境读取，禁止写入日志、错误弹窗或示例配置——只留占位符

## 门禁
- review 按上面规则逐条核对（自动化检查待 M1 建立测试后补）
