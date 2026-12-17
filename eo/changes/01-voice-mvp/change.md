---
id: voice-mvp
seq: 1
title: 语音对话 MVP
summary: 长按热键说一句话，松开即看到文字并听到 DeepSeek 语音回答
brief: 按住 Ctrl+Shift+Space 说一句话，松开后底部胶囊显示转写与回答并朗读出来。启动命令 `.venv/Scripts/python.exe -m voice_assistant`，需先在 .env 填入 DEEPSEEK_API_KEY；自动 66 项测试与人工验收均通过。
status: archived
type: bootstrap
gates: [plan-review, test, code-review]
base_commit: 1c164d2
commits: [8a1ffc7, cbc4090, df6bb96, 5e5048e, 26ea363, 4c24df7, d102a8a]
created: 2026-12-18
---

# #1 语音对话 MVP

## §1 解决什么问题
语音助手从零起步，先打通「长按热键说话 → 松开得到 DeepSeek 文字与语音回答」的核心闭环。
已定：
- Python 3.12 + PySide6 托盘/悬浮 HUD；只做语音对话助手，不做听写粘贴（用户确认）
- HUD 采用方案 A「底部深色悬浮胶囊」（原型 eo/prototype/2026-12-18-hud/variant-a-capsule.html，用户确认）
- 多轮上下文保留最近 10 轮，仅内存保存、重启清空（用户确认多轮；存储范围按推荐）
- 只用 DeepSeek 官方 API：ASR `/v1/tools/asr`、对话 `deepseek-flash`、TTS `/v1/tools/tts`（用户要求 + 官方文档）
- 开始/结束音效由 plinkfx MCP 渲染到 `assets/sounds/`（用户要求）

## §2 完成后我应该看到什么
- [x] AC-1 [人工·阻塞] 配置 Key 后启动，按住 Ctrl+Shift+Space 听到开始音效并说话，松开听到结束音效；几秒后底部胶囊显示转写文本、回答文本并朗读出来（人工：实际长按热键问一句）
- [x] AC-2 [自动·阻塞] 模拟按下/松开热键：按下开始录音、松开生成 16 kHz 16 位单声道 WAV，并触发开始/结束音效；不足 0.3 秒或静音时提示「说话时间太短」且不请求 ASR
- [x] AC-3 [自动·阻塞] 模拟录音 + mock DeepSeek 下，管线按 ASR→对话→TTS 运行，HUD 状态依次进入 recording→recognizing→thinking→speaking 并显示转写与回答文本
- [x] AC-4 [自动·阻塞] 第二次提问携带上一轮问答；超过 10 轮只保留最近 10 轮；重启后历史为空
- [x] AC-5 [自动·阻塞] 播报中再次按下热键，TTS 立即停止并进入新一轮录音，旧回答不覆盖新状态
- [x] AC-6 [自动·阻塞] 未配置 DEEPSEEK_API_KEY 时启动显示「未配置 DeepSeek API Key」提示且无未捕获异常；日志、界面与错误中不出现密钥明文
- [x] AC-7 [自动·阻塞] ASR/对话/TTS 返回 503 或 429 时自动重试一次，仍失败则 HUD 显示可读错误（如「服务繁忙，请稍后重试」），应用存活且可再长按
- [x] AC-8 [人工·非阻塞] 胶囊不抢键盘焦点（在记事本打字时出现不打断输入），托盘可退出并释放热键与录音（人工：触发后在记事本继续打字，再右键托盘退出）

## §3 验收与边界
- 怎么验：自动项由 eo-test 闸门执行，证据写入 test.md；implement 批末先自验登记 implement.md；人工项照 acceptance.md 勾选
- 不通过：阻塞项不过禁止归档，回 implement 修；非阻塞项记入 eo/backlog.md
- 必读约束：eo/handbook/constraints/voice.md、ui.md；通用：comments、commit
- 写入范围：pyproject.toml、.env.example、src/voice_assistant/、assets/sounds/、tests/、DESIGN.md、eo/docs/README.md、eo/handbook/deploy/local-dev.md、eo/handbook/constraints/{voice,ui}.md、eo/changes/01-voice-mvp/

## §4 拆批
### Batch 1（MVP 地基）
- [x] TODO-1 项目骨架与配置：pyproject.toml、src/voice_assistant 包与 `python -m voice_assistant` 入口；读取 .env/环境变量，缺 Key 给可见提示；日志脱敏（文件：pyproject.toml、src/voice_assistant/{__init__,__main__,config,logging_setup}.py；AC-6）
- [x] TODO-2 音效素材：用 plinkfx MCP 选并渲染开始/结束音效，经 check_sound 校验（文件：assets/sounds/voice-start.wav、voice-end.wav；AC-1、AC-2）
- [x] TODO-3 DeepSeek 客户端：封装 ASR/对话/TTS，错误映射，429/503/504 重试一次，base_url 与 transport 可注入（文件：src/voice_assistant/deepseek.py；AC-3、AC-6、AC-7）
### Batch 2（主链路与界面）
- [x] TODO-4 热键与音频：Ctrl+Shift+Space 按下/松开（忽略自动重复）驱动录音，输出 16 kHz 16 位单声道 WAV；短录音/静音判定；播放音效与 TTS，热键可打断（文件：src/voice_assistant/{hotkey,audio}.py；AC-1、AC-2、AC-5）
- [x] TODO-5 对话管线与多轮记忆：状态机与 ASR→对话→TTS 编排、最近 10 轮上下文、错误恢复（文件：src/voice_assistant/{conversation,pipeline}.py；AC-3、AC-4、AC-5、AC-7）
- [x] TODO-6 悬浮 HUD 与托盘（方案 A）：六状态胶囊、不抢焦点、展示转写与回答、托盘退出（文件：src/voice_assistant/{hud.py,app.py}；AC-1、AC-3、AC-8）
### Batch 3（验证与文档）
- [x] TODO-7 自动化测试与文档回写：pytest 覆盖 AC-2~AC-7（模拟热键/录音/mock HTTP）；DESIGN.md 定稿方案 A token；更新 docs/README.md、local-dev.md、voice.md、ui.md；写 acceptance.md 并采 HUD 截图（文件：tests/、DESIGN.md、eo/docs/、eo/handbook/、eo/changes/01-voice-mvp/acceptance.md；AC-2~AC-8）

## §5 风险与开放问题
- 风险信号：命中「权限/安全边界」（全局键盘监听、API Key 管理）→ 挂方案审查 + 测试 + 代码审查；命中「外部契约」（DeepSeek ASR/TTS/对话）→ 方案审查；命中「AC ≥5 / 多模块」与「UI 分层」→ 代码审查；未命中「不可逆操作」。jev 复判未执行（当前环境无 jev）
- OQ-1 真实 DeepSeek 端到端需用户本机配置 Key 后走人工验收，自动测试只用 mock
- OQ-2 TTS 默认音色 stella，可选 tide 经环境变量覆盖，设置界面留 M3
- OQ-3 开始/结束音效具体曲目在 Batch 1 由 plinkfx 选取并附试听依据
