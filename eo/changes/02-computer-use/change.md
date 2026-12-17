---
id: computer-use
seq: 2
title: 电脑操作代理
summary: 一句话让助手看懂屏幕并点击输入，高风险动作先语音确认
brief: 按住热键说「帮我打开记事本并输入今天的待办」，助手会看屏、点击并输入，完成后语音汇报；高风险动作先语音询问，按住热键说「确认」才继续。启动命令 `.venv/Scripts/python.exe -m voice_assistant`，需在 .env 配置 DEEPSEEK_API_KEY；自动 125 项测试与人工验收均通过。
status: archived
type: feature
gates: [plan-review, test, code-review]
base_commit: 57cc437
commits: [82b3bcb, 92d4854, 91a0eb0, c1248bf, e36bd84, 2d3d89c]
created: 2026-12-18
---

# #2 电脑操作代理

## §1 解决什么问题
助手现在只能聊天；用户想开口让它代自己在屏幕上点击、输入、打开应用，同时保留随时打断与高风险确认。
已定：
- 统一入口：同一热键说话，`deepseek-flash` 经函数调用自行决定直接回答还是调用 `computer_*` 工具进入操作循环（用户确认）
- 高风险动作（删除文件、支付/下单、发送消息、提交表单、关机/重启、安装软件）执行前暂停并语音询问；按住热键说「确认」才继续，说其他内容取消（用户确认；类别见 computer-use.md）
- 始终关闭思考模式；操作循环截主屏全屏 PNG 并附带前台窗口标题/矩形，坐标用主屏物理像素（用户确认关闭思考；截图范围按假设）
- API 依据：官方 Computer Use = 视觉图片块（image_url base64）+ OpenAI 兼容 tools + 工具结果回传（官方文档 2026-12-17）
- HUD 沿用 M1 方案 A 与现有 token，仅扩展 `acting` 态展示动作与确认提示（假设）

## §2 完成后我应该看到什么
- [x] AC-1 [人工·阻塞] 长按热键说「帮我打开记事本并输入今天的待办」，松开后 HUD 显示「正在操作…」及每步动作，记事本被打开并输入文字，结束有语音与文字汇报（人工：现场演示一次）
- [x] AC-2 [自动·阻塞] 模拟截图 + mock 模型返回 click/type_text/open_app，代理按序执行并把动作结果（含新截图）回传模型直到完成；HUD 收到 acting 步骤更新
- [x] AC-3 [自动·阻塞] 执行层覆盖 click/double_click/right_click/move/drag/scroll/type_text/press_key/hotkey/open_app；越界坐标被拒绝并返回可读错误给模型，不崩溃
- [x] AC-4 [自动·阻塞] 多步循环受最大步数与超时限制；达到上限、模型结束或报错时停止并给可读总结；普通问答不调用工具，行为与 M1 一致
- [x] AC-5 [自动·阻塞] 高风险动作执行前暂停：播放语音询问并显示等待确认；按住热键说「确认」继续执行；说其他内容（含「取消」「不要」）取消且不执行，语音/文字告知
- [x] AC-6 [自动·阻塞] 操作执行中按下热键立即中止循环并回到新一轮录音，之后不再产生键鼠动作；UAC/锁屏/无权限给可读提示不崩溃
- [x] AC-7 [人工·非阻塞] 操作与确认提示的 HUD 文字清晰可读、不抢焦点，语音汇报听感自然（人工：观看一次完整操作过程）

## §3 验收与边界
- 怎么验：自动项由 eo-test 闸门执行，证据写 test.md；implement 批末先自验记 implement.md；人工项照 acceptance.md 勾选
- 不通过：阻塞项不过禁止归档，回 implement 修；非阻塞项记 eo/backlog.md
- 必读约束：eo/handbook/constraints/computer-use.md、ui.md、voice.md；通用：comments、commit
- 写入范围：pyproject.toml、.env.example、src/voice_assistant/、tests/、scripts/、DESIGN.md、eo/docs/README.md、eo/docs/modules/、eo/handbook/constraints/{computer-use,ui,voice}.md、eo/handbook/deploy/local-dev.md、eo/changes/02-computer-use/

## §4 拆批
### Batch 1（地基：采集、执行层、工具调用）
- [x] TODO-1 屏幕采集与窗口信息：截主屏 PNG base64、前台窗口标题/矩形、锁屏/UAC 识别，可注入假采集（文件：src/voice_assistant/screen.py；AC-1、AC-2、AC-6）
- [x] TODO-2 本机执行层：click/double_click/right_click/move/drag/scroll/type_text/press_key/hotkey/open_app/wait 映射到 pyautogui/剪贴板/os.startfile，坐标越界拒绝，可注入后端（文件：src/voice_assistant/executor.py；AC-1、AC-2、AC-3、AC-6）
- [x] TODO-3 DeepSeek 视觉与工具调用：chat_with_tools 支持 image_url base64 图片块、tools 定义、assistant tool_calls 与 tool 消息（含截图图片块）回传、复用重试与错误映射（文件：src/voice_assistant/deepseek.py；AC-2、AC-4、AC-6）
### Batch 2（代理循环、确认与界面）
- [x] TODO-4 Computer Use 代理循环：computer_* 工具 schema 与系统提示、截图→模型→执行→回传循环、最大步数/超时、finish 总结、每步回调（文件：src/voice_assistant/computer_agent.py；AC-1、AC-2、AC-4、AC-6）
- [x] TODO-5 管线路由与语音确认：首轮带工具对话判普通问答/操作，接入代理；高风险动作暂停→TTS 询问+HUD 提示→按住热键说「确认」继续、其他取消；中断/退出取消循环（文件：src/voice_assistant/pipeline.py、models.py；AC-1、AC-2、AC-4、AC-5、AC-6）
- [x] TODO-6 HUD 操作态与确认提示：acting 展示当前动作/等待确认/结果文本，沿用 DESIGN.md token（文件：src/voice_assistant/hud.py、theme.py、DESIGN.md；AC-1、AC-2、AC-5、AC-7）
### Batch 3（验证与文档）
- [x] TODO-7 自动化测试与文档回写：pytest 覆盖 AC-2~AC-6；真实 deepseek-flash 截图+工具调用联调一次；更新 computer-use.md、ui.md、voice.md、local-dev.md、docs/README.md 与新模块文档；写 acceptance.md 与截图（文件：tests/、scripts/、eo/docs/、eo/handbook/、eo/changes/02-computer-use/acceptance.md；AC-1~AC-7）

## §5 风险与开放问题
- 风险信号：命中「权限/安全边界」（控制键鼠、高风险确认）→ 方案审查+测试+代码审查；命中「外部契约」（DeepSeek 视觉与工具调用、工具消息带图）→ 方案审查；命中「不可逆操作」（删除/提交等动作）→ 方案审查+测试；命中「AC≥5/多模块」与「UI」→ 代码审查；jev 复判未执行
- OQ-1 模型返回坐标与内部缩放后像素的对应关系需在实现首轮用真实截图联调验证，必要时自行缩放并做坐标换算
- OQ-2 高风险判定基于任务文本、模型动作描述与输入关键字的确定性规则，可能漏判，以「确认暂停 + 可随时中断」兜底
- OQ-3 工具消息携带图片块、多步上下文长度与 token 成本需真实联调确认上限
