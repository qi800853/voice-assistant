# 实现记录 — #1 语音对话 MVP

> 状态：完成（自验通过，待闸门）｜ 基线 59a4f99 ｜ 更新 2026-12-18

## 产物
| 模块 | 关键路径 | 说明 |
|---|---|---|
| 配置与日志 | `src/voice_assistant/config.py`、`logging_setup.py` | .env/环境变量读取、缺 Key 提示、`RedactingFormatter` 脱敏 |
| 音效素材 | `assets/sounds/voice-start.wav`、`voice-end.wav` | plinkfx `confirm`/`drop` 渲染并 `check_sound` 通过 |
| DeepSeek 客户端 | `src/voice_assistant/deepseek.py` | ASR/对话/TTS、关闭思考、429/503/504 与网络错误重试一次、transport 可注入 |
| 热键与音频 | `src/voice_assistant/hotkey.py`、`audio.py` | 长按忽略重复、16k/16bit/单声道 WAV、静音/过短判定、可打断播放 |
| 对话管线 | `src/voice_assistant/pipeline.py`、`conversation.py`、`models.py` | 状态机、代际隔离、最近 10 轮内存上下文、错误恢复 |
| 界面与入口 | `src/voice_assistant/hud.py`、`app.py`、`theme.py`、`scripts/capture_hud_shots.py` | 底部深色胶囊六状态、不抢焦点、托盘退出、截图脚本 |
| 测试 | `tests/`（45 项） | 覆盖 AC-2~AC-7、HUD 窗口属性与状态渲染 |

## 关键取舍
- 对话关闭思考模式（`thinking.type=disabled`），降低语音场景首字延迟
- 每次热键按下递增代际号并重建 cancel Event：新轮次立即停播旧 TTS，旧轮次晚到结果按代际丢弃
- 错误原因在胶囊主行、下一步提示在下方子框，避免长密钥配置说明把胶囊撑宽
- 胶囊圆角取 22px：Qt QSS 圆角超过控件半高会整框失效，22px 在六状态高度下均生效
- 待用户裁决：无

## 自验
| AC | 命令或操作 | 结果 |
|---|---|---|
| AC-2 | `pytest tests/test_audio_hotkey.py -q` | ✅ 9 passed：热键状态机、WAV 头 16k/1ch/16bit、音效触发、过短/静音不调 ASR |
| AC-3 | `pytest tests/test_audio_hotkey.py tests/test_hud.py -q` | ✅ 状态序 recording→recognizing→thinking→speaking→idle，转写/回答文本进 HUD；截图 `shots/2-*.png` |
| AC-4 | `pytest tests/test_pipeline.py -q` | ✅ 第二轮携带上一轮、12 轮裁剪为最近 10 轮、新实例历史为空 |
| AC-5 | `pytest tests/test_pipeline.py -q` | ✅ 播报中按热键 1.5s 内停播并回到 recording，旧轮次无状态写入；慢回答不覆盖新录音 |
| AC-6 | `pytest tests/test_config_logging.py tests/test_pipeline_edges.py -q`；真实启动冒烟 | ✅ 缺 Key（含真实 DeepSeekClient）返回 error 更新且不联网；日志脱敏测试通过；启动日志正常 |
| AC-7 | `pytest tests/test_deepseek.py tests/test_pipeline.py -q` | ✅ 429/503/504 各重试一次并映射可读错误；失败后再次长按可恢复 |
| 真实 API | 脚本调用 `DeepSeekClient` TTS→ASR→对话 | ✅ TTS 返回 105644 字节 RIFF；ASR 回读「你好，我是语音助手。」；对话返回「连接成功」 |
| 全量 | `.venv/Scripts/python.exe -m pytest -q` | ✅ 45 passed |
| AC-1/AC-8 | 人工验收（见 acceptance.md） | ⏳ 待用户验证 |

入口：`.venv/Scripts/python.exe -m voice_assistant`

## 偏离 change
- 无（缺失 Key 的下一步提示显示在胶囊下方子框而非键帽位，行为与 AC-6 一致；已同步 ui.md）

## 修复回执
| 条目 | 修复位置 | 根因与修法 | 同层验证 |
|---|---|---|---|
| P-1 | `eo/changes/01-voice-mvp/change.md` §3 | 写入范围补 `.env.example` | 文档核对 |
| T-1 | `src/voice_assistant/deepseek.py` | `DeepSeekClient` 补 `has_api_key` 属性，供 `Pipeline.initial_update()` 判断缺 Key | `.venv/Scripts/python.exe -m pytest -q` ✅ 66 passed |
