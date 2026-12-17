# 方案审查 — #2 电脑操作代理
> 结论：可进入 implement（P0 0 / P1 1）｜ 基线 57cc437 ｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 状态 | 处置（修订方填） |
|---|---|---|---|---|---|
| P-1 | P1 | 高风险动作判定未指定唯一公共模块归属，若只在管线里做，代理循环或执行层旁路调用时会绕过确认 | §4 TODO-5 / `eo/handbook/constraints/computer-use.md` | open | 建议本 change 内收敛为一个确定性的共享安全模块（被代理执行前唯一调用）并把判定规则写进 computer-use.md，不改 AC |

## 前提核验
| 断言 | 基线 | 证据 | 判定 |
|---|---|---|---|
| `deepseek-flash` 支持视觉图片输入，且图片可出现在 tool 消息中 | 外部文档 2026-12-17 查证 | api-docs.deepseek.com `guides/vision`（image_url base64、PNG/JPEG、tool 消息可含图片、单图 ≤32 MiB） | 成立 |
| 对话 API 为 OpenAI 兼容 tools 格式，可返回 tool_calls 并回传 tool 消息 | 外部文档 2026-12-17 查证 | `guides/tool_calls`、`api/create-chat-completion`（tools 为 function 数组） | 成立 |
| `deepseek-flash`（V4.1-Flash-1214+）支持 Computer Use 能力，客户端负责截图与执行 | 外部文档 2026-12-17 查证 | `guides/computer_use`（官方未定义固定工具 schema，由客户端定义动作并执行） | 成立（工具 schema 自定，逻辑坐标待真机联调 OQ-1） |
| M1 管线可扩展出工具调用与语音确认，且有 66 项回归测试兜底 | HEAD 57cc437 | `src/voice_assistant/pipeline.py`、`tests/`（66 passed） | 成立 |
| M2 六个出口项已由 #2 认领、路线图 M2 进行中 | HEAD 工作区 | `eo/docs/milestones.md` M2 节均带（#2） | 成立 |

## 试过的攻击面
- 交互语义冲突：确认等待时按热键是「说确认」而非中断，AC-5/AC-6 已区分「操作执行中」与「确认等待」；取消词含否定词（取消/不要）必须拒绝
- 路由反例：普通问答（如「明天天气」）首轮不得误触发工具；模型只返回文本时走 M1 原链路
- 安全失败路径：模型幻觉坐标越界、连续多步误点击、高风险动作未描述清楚、UAC/锁屏时截屏异常、确认时 ASR 失败默认拒绝
- 循环收敛：最大步数/超时/模型报错/热键中断都必须停止并给可读结果，不能死循环或残留按键
- 粒度：change.md 57 行（≤60）、TODO 7 条（≤10）、OQ 3 条（≤3）；AC 均有自动/人工归属与异常路径；写入范围覆盖新模块与依赖
- 未发现 P0：AC 可验收、映射完整、外部前提经官方文档核实、无占位词
