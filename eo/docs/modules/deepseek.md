# 模块：DeepSeek 服务

## 怎么工作
- `src/voice_assistant/deepseek.py` 的 `DeepSeekClient` 封装三个官方接口，全部带 `Authorization: Bearer <key>`：
  - `asr(wav_bytes)` → `POST /v1/tools/asr`，multipart 发送 `file` 字段，取响应 `text` 并去空白。
  - `chat(messages)` → `POST /chat/completions`，请求体 `{model: deepseek-flash, messages, thinking: {type: disabled}}`，取 `choices[0].message.content`；`chat_with_tools(messages, tools)` 走同一端点并返回 `AssistantTurn(content, tool_calls, raw_message)` 供电脑操作代理循环使用（详见 `computer-use.md`）。
  - `tts(text)` → `POST /v1/tools/tts`，请求体 `{text, voice_id, format: wav}`，返回音频字节。
- `_request` 是所有请求的唯一出口：无 Key 时直接抛 `DeepSeekError("未配置 DeepSeek API Key", hint=...)` 且不发请求；每次用 `httpx.Client(transport=..., timeout=...)` 发送，`transport`、`sleep` 可注入；429/503/504 与 `TimeoutException`/`TransportError` 最多重试一次（等待 `retry_delay`），仍失败按中文可读文案抛 `DeepSeekError`，不透传响应体。
- `has_api_key` 属性供管线判断启动提示；构造时 `register_secret` 登记密钥供全局脱敏。

## 为什么这样
- 只接 DeepSeek 官方 API（红线），端点与模型名经 2026-12-17 官方文档核实；真实调用实测 TTS 返回 24 kHz/16 位/单声道 WAV。
- 关闭思考模式：语音回复要求低延迟，非思考模式首字更快。
- 可注入 transport/sleep、不读真实环境：测试可完全用 `httpx.MockTransport` 覆盖重试与错误映射，不花钱、不依赖网络。
- 所有错误收敛到 `DeepSeekError(user_message, hint, status_code)`，UI 只认这一种异常即可。

## 取舍
- 非流式调用：ASR 本身不支持流式，对话与 TTS 为了 MVP 简单也走非流式，代价是回答生成与合成期间用户等待整段返回。
- 每次请求新建 `httpx.Client`：无连接复用，换取实现简单与测试隔离。
- 不切分超过 10,000 计费字符的 TTS 文本；不实现自动降级或余额查询。

## 会在哪里坏
- 官方响应结构变化 → `chat`/`asr` 捕获解析异常并提示「返回异常，请稍后重试」。
- 401/402/403/404/500 已在 M3 #3 映射为带原因与下一步的中文提示（见 `_status_message/_status_hint`）；400 仍较通用，超过 10,000 字符的回答会命中这类 400。
- 网络卡住时单次请求最长阻塞工作线程 120 秒；这期间用户再次按热键会开启新轮次并丢弃旧结果，但旧请求仍会跑到返回/超时。
- 429/503/504 只重试一次；持续繁忙时给用户「服务繁忙，请稍后重试」并保持应用存活。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
