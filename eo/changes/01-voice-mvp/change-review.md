# 方案审查 — #1 语音对话 MVP
> 结论：可进入 implement（P0 0 / P1 1）｜ 基线 59a4f99 ｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 状态 | 处置（修订方填） |
|---|---|---|---|---|---|
| P-1 | P1 | 写入范围未列 `.env.example`，而 OQ-2 允许用环境变量覆盖 TTS 音色，新增变量后找不到占位说明 | §3 写入范围 / §5 OQ-2 | fixed | 已补入 §3 写入范围，implement 时同步占位符（不改 AC） |

## 前提核验
| 断言 | 基线 | 证据 | 判定 |
|---|---|---|---|
| 仓库尚无应用代码、依赖清单与测试 | HEAD 59a4f99 | `git show --stat 59a4f99`（仅文档、原型与 skill） | 成立 |
| DeepSeek 官方提供 ASR/TTS 独立接口，对话模型名为 `deepseek-flash` | 外部文档 2026-12-17 查证 | api-docs.deepseek.com `guides/asr`（`/v1/tools/asr`、16 位 PCM WAV、≤120s/8MiB）、`guides/tts`（`/v1/tools/tts`、wav/pcm、stella/tide）、`quick_start/pricing`（`deepseek-flash`） | 成立 |
| 方案 A 原型与截图存在，六个状态齐全 | HEAD 59a4f99 | `eo/prototype/2026-12-18-hud/variant-a-capsule.html` 与 `shots/a-speaking.png`、`a-recording.png` | 成立 |
| plinkfx MCP 可用于渲染音效 | 本会话工具清单 | `mcp__plinkfx__list_sounds/render_sound/check_sound` schema 已加载 | 成立 |
| 路线图 M1 七个出口项均已由 #1 认领 | HEAD 工作区 | `eo/docs/milestones.md:18-26` 均带（#1） | 成立 |

## 试过的攻击面
- AC 反例：播报中再按热键（AC-5 与 AC-4/旧回答晚到覆盖新状态）、按住不足 0.3 秒与静音（AC-2）、缺 Key 启动（AC-6）、503/429 重试耗尽（AC-7）、超过 10 轮裁剪与重启清空（AC-4）、未抢焦点（AC-8）
- 映射核对：8 条 AC 每条至少被 1 条 TODO 覆盖；7 条 TODO 均带文件与 AC，无悬空项、无占位词
- 失败路径推演：UI 线程阻塞（ui.md 规则已被 TODO-6 纳入）、全局键盘自动重复（TODO-4 显式忽略）、密钥落日志（TODO-1 脱敏 + AC-6）、Qt 置顶抢焦点（TODO-6 + AC-8）
- 硬指标：change.md 58 行（≤60）、TODO 7 条（≤10）、OQ 3 条（≤3）；风险信号与豁免记录齐全
- 未发现 P0：AC 均可独立验证、已定项与拆批自洽、外部前提经官方文档核实
