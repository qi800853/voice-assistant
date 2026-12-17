# 代码审查 — #1 语音对话 MVP
> 结论：有保留通过（P1 1）｜ 基线 59a4f99..288a548（含 [voice-mvp] 提交至 288a548）｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 根因 | 状态 |
|---|---|---|---|---|---|
| R-1 | P1 | 识别/思考状态未显示「可中断」提示，未完全满足 ui.md 硬约束 | `src/voice_assistant/hud.py` `apply_update`（STATE_RECOGNIZING / STATE_THINKING） | implementation | open |

## AC 覆盖
| AC | 结果 | 依据 |
|---|---|---|
| AC-1 | ⚠️ 待人工 | 热键→录音→ASR→对话→TTS→HUD 全链路已实现；真实 TTS→ASR→对话已实测；长按热键验收见 acceptance.md |
| AC-2 | ✅ | `hotkey.py` `HotkeyTracker`、`audio.py` `Recorder`/`encode_wav`；`tests/test_audio_hotkey.py`、`tests/test_audio_edges.py` |
| AC-3 | ✅ | `pipeline.py` 状态流转、`hud.py` `apply_update`；`tests/test_audio_hotkey.py`、`tests/test_hud.py`、`shots/2-*.png` |
| AC-4 | ✅ | `conversation.py` `deque(maxlen=10)`、`pipeline.py` `_commit_turn`；`tests/test_pipeline.py` |
| AC-5 | ✅ | `pipeline.py` `_generation`/`_cancel`/`_emit_current`；`tests/test_pipeline.py` |
| AC-6 | ✅ | `config.py`、`DeepSeekClient.has_api_key`、`logging_setup.py` `redact`/`RedactingFormatter`；`tests/test_config_logging.py`、`tests/test_pipeline_edges.py` |
| AC-7 | ✅ | `deepseek.py` 重试与错误映射、`pipeline.py` `_error_update`；`tests/test_deepseek.py`、`tests/test_pipeline.py` |
| AC-8 | ⚠️ 待人工 | `hud.py` 窗口标志、`app.py` 托盘退出；`tests/test_hud.py`；人工走查见 acceptance.md |

## 硬约束核对
- 红线「密钥不进代码/日志/提交」：✅ 密钥只在 `.env`；日志与界面错误经 `redact`；提交扫描无明文
- 红线「只用 DeepSeek 官方 API」：✅ `deepseek.py` 仅调 `api.deepseek.com` 的 ASR/TTS/chat
- 红线「电脑操作可中断、高风险确认」：M1 未涉及电脑操作，不适用
- 红线「热键与开始/结束音效」：✅ `hotkey.py` + `audio.py` 异步音效；voice.md 参数一致
- voice.md：✅ 16k/16bit/单声道、0.3s/RMS100 判定、503/429/504 重试一次、50ms 分片可打断、对话关闭思考
- ui.md：⚠️ R-1（识别/思考缺可中断提示）；token 唯一来源（`theme.py` 镜像 DESIGN.md）、不抢焦点、工作线程、错误双行提示均满足
- 通用 comments：✅ 新增代码无流程溯源标注；commit：✅ 均带 `[voice-mvp]` 前缀

## 试过的攻击面
- 竞态：播报中/思考中/慢回答时再次按热键 → 代际号丢弃旧结果、cancel Event 停播
- 错误路径：缺 Key、麦克风启动失败、录音停止失败、空转写、空回答、TTS 失败、429/503/504 重试耗尽、超时/网络错误 → 可读错误且可恢复
- 边界：0.1s 短录音、静音、空录音 WAV、8 位/损坏 WAV、>10 轮裁剪、重启清空
- 真实契约：TTS 返回 24 kHz/16 位/单声道 WAV（流式头 `nframes=0x7FFFFFFF`，`decode_wav` 读得实际 38400 字节可播）；ASR 回读与对话实测通过
- 安全：异常消息与日志脱敏、不透传错误响应体、HUD 不可聚焦且鼠标穿透
- 未发现 P0

## 非阻塞观察
- P2 多显示器时 HUD 固定出现在主屏底部（`QApplication.primaryScreen()`），建议后续按光标所在屏定位（去向：记入 eo/backlog.md）
- P2 思考态的长问题子框未开启换行，超宽会被裁切（去向：记入 eo/backlog.md）
- P2 超过 10,000 计费字符的回答 TTS 会命中 400 并提示「语音合成请求无效」，可后续截断或分段（去向：记入 eo/backlog.md）
- P2 旧轮次 worker 在锁外读 `conversation.messages_for` 可能与新一轮 `add_turn` 并发，最坏抛异常被捕获且不写状态（去向：记入 eo/backlog.md）
