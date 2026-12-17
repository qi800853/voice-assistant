# 测试报告 — #1 语音对话 MVP
> 结论：通过（P0 0）｜ 基线 5e5048e ｜ 更新 2026-12-18

| ID | 级别 | 失败现象 | 位置 | 状态 |
|---|---|---|---|---|
| T-1 | P0 | 真实 `DeepSeekClient` 没有 `has_api_key` 属性，`Pipeline.initial_update()` 误判为已配置；缺 Key 启动时不会显示「未配置 DeepSeek API Key」，违反 AC-6 | `src/voice_assistant/deepseek.py`（`has_api_key` 已补）；用例 `tests/test_pipeline_edges.py::test_missing_key_at_runtime_with_real_client_reports_config_error` | verified |

## 复核
- 修复回执：`implement.md`「修复回执」T-1（提交 5e5048e，`DeepSeekClient.has_api_key`）
- 复测：`.venv/Scripts/python.exe -m pytest -q` → `66 passed`；原失败用例通过
- 无其余 open 阻塞项

## 补缺摘要
- 新增 4 个测试文件共 21 条补缺用例（总 66 条）：
  - `tests/test_audio_edges.py`（4）：非法/8 位 WAV 拒绝、预停止播放返回 False、麦克风启动失败映射、重复 start 防重入与空录音
  - `tests/test_deepseek_edges.py`（8）：超时重试映射、400/408/500/401 状态映射、空/畸形响应、自定义 base_url 与 voice_id
  - `tests/test_pipeline_edges.py`（6）：无按下松开/重复按下忽略、空转写/空回答、TTS 失败与录音失败恢复、失败轮次不入历史、真实缺 Key 客户端行为、shutdown 中止录音
  - `tests/test_hud_app_edges.py`（4）：先更新后 show 的居中、无转写/无 hint 子框隐藏、托盘图标创建、pynput 键名映射
- 已有 45 条用例审阅：断言真实、无硬编码特判、无流程溯源注释
- AC 覆盖：AC-2~AC-7 由自动测试覆盖；AC-1、AC-8 为人工项，见 acceptance.md
- 真实接口一次性证据：`DeepSeekClient` TTS→ASR→对话实测通过（见 implement.md「自验」）
