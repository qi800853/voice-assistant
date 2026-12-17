# 语音助手 — 按住热键说话、松开即得语音回答并能操作电脑的 Windows 桌面语音助手

面向 Windows 桌面用户的语音对话助手：长按 Ctrl+Shift+Space 说话，松开后经 DeepSeek 官方 ASR 转写、模型理解并回答，回复用 TTS 朗读；需要时可替用户在屏幕上点击、输入、打开应用。
边界：只做 Windows 桌面端；语音与模型能力全部走 DeepSeek 官方 API，不自建模型、不做听写粘贴模式、不做云端服务。
当前阶段：M1 语音对话 MVP（进行中，详见 eo/docs/milestones.md）

## 北极星
> 按住 Ctrl+Shift+Space 说一句话并松手，就能听到助手用语音给出答案，并看着它替自己在屏幕上点击、输入、打开应用完成任务。
1. 一句话跑通：装上后按热键说话，语音进、语音出，几秒内有回答
2. 说人话就能控屏：看得懂屏幕，能完成点击、输入、滚动、打开应用
3. 随时可控可信：全过程状态可见、可随时打断，高风险动作先确认，密钥不进仓库

## 目录
| 路径 | 是什么 | 什么时候读 |
|---|---|---|
| DESIGN.md | Design Token 唯一来源（托盘与悬浮 HUD） | 任何 UI 改动前 |
| eo/ | 设计、决策、手册、变更 | 按下表一跳直达 |
| .env.example | 本机配置样例（密钥等，真实 .env 不入库） | 本地运行前 |

## 动手前先读
| 要做的事 | 先读 |
|---|---|
| 了解系统怎么工作、当前状态 | eo/docs/README.md |
| 改热键、录音、音效、ASR/TTS 播放 | eo/handbook/constraints/voice.md |
| 写界面、托盘与悬浮 HUD、改样式 | eo/handbook/constraints/ui.md；DESIGN.md |
| 改电脑操作/屏幕点击代理 | eo/handbook/constraints/computer-use.md |
| 编辑任何代码 / 提交 | 通用：comments、commit |
| 查某个设计为什么这么定 | eo/decisions.md |
| 本地起环境、配置密钥 | eo/handbook/deploy/local-dev.md |

## 红线（违反即停）
- 任何密钥不得写进代码、文档、日志或提交——只从本机环境变量/.env 读取，.env 不入库
- 语音与模型能力只用 DeepSeek 官方 API（ASR/TTS/对话/Computer Use 用 deepseek-flash），不自建本地模型替代
- 电脑操作必须可中断，高风险动作先经用户确认，不得绕过 UAC/锁屏
- 热键契约固定为 Ctrl+Shift+Space 长按开始、松开结束，开始/结束音效必须播放

冲突时以此为准：eo/decisions.md 最新条 > eo/docs > eo/handbook > eo/research

<!-- eo:start -->
## 工作流
- 新需求或改功能用 /eo-change，串起来跑用 /eo-loop，修 bug 用 /eo-fix
- 你说「记下来」时用 /eo-record：决策写 eo/decisions.md，规则写 eo/handbook/constraints/（换到同类项目也成立的进通用库），待办写 eo/backlog.md
- 表里写「通用：x」的读 .codebuddy/skills/eo-skills/eo-shared/constraints/x.md；本项目用到哪些见 eo/handbook/INDEX.md
- 多处或多步改动守三条变更卫生（详见 .codebuddy/skills/eo-skills/eo-shared/change-hygiene.md）：共享事实源前置抽唯一定义 / 同构对称路径同步闭环 / 跨批合流复核「上游新输出→下游状态输入」
- 长任务收尾按四条汇报：做了什么 / 为什么 / 产出在哪 / 遇到的问题
<!-- eo:end -->
