# 代码审查 — #2 电脑操作代理
> 结论：有保留通过（P1 2）｜ 基线 e528b37..65420cc（含 [computer-use] 提交至 65420cc）｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 根因 | 状态 |
|---|---|---|---|---|---|
| R-1 | P1 | 锁屏/UAC 时只把错误作为工具结果回传，依赖模型自行收敛；模型若反复重试会耗尽 20 步，最终文本可能不含 UAC 提示 | `src/voice_assistant/computer_agent.py` `_handle_call` blocked 分支（截图与非截图动作） | implementation | open |
| R-2 | P1 | `open_app` 接受任意应用名/路径并直接 `os.startfile`，高风险关键字只拦 cmd/powershell/regedit/taskkill；带路径分隔符或 `.exe/.bat/.cmd/.ps1` 后缀可绕过确认 | `src/voice_assistant/executor.py` `open_app`、`src/voice_assistant/safety.py` `assess_risk` | implementation | open |

## AC 覆盖
| AC | 结果 | 依据 |
|---|---|---|
| AC-1 | ⚠️ 待人工 | 真实密钥下截图→工具调用→图片回传→模型描述前台窗口已联调；真实点击输入操作与语音汇报见 acceptance.md |
| AC-2 | ✅ | `tests/test_m2_agent.py`、`tests/test_m2_pipeline.py`、`tests/test_m2_edges.py`：工具按序执行、截图图片块回传、acting 步骤更新 |
| AC-3 | ✅ | `tests/test_m2_safety_executor.py`、`tests/test_m2_edges.py`：全部动作映射、越界/非法参数拒绝 |
| AC-4 | ✅ | `tests/test_m2_agent.py` 最大步数/超时/结束；`tests/test_m2_pipeline.py` 普通问答走原链路 |
| AC-5 | ✅ | `tests/test_m2_pipeline.py`、`tests/test_m2_edges.py`：暂停询问、确认继续、取消/短录音/关闭取消均不执行 |
| AC-6 | ✅（记 R-1） | `tests/test_m2_pipeline.py` 热键中止与 UAC mock；`tests/test_m2_edges.py` 等待确认 shutdown；真实锁屏未演练 |
| AC-7 | ⚠️ 待人工 | `shots/2-acting.png`、`2-confirm.png` 与 `tests/test_m2_pipeline.py::test_hud_displays_acting_detail_and_hint`；听感与真机过程人工过目 |

## 硬约束核对
- 红线「密钥不进代码/日志/提交」：✅ 未新增密钥路径，日志与错误经 `redact`
- 红线「只用 DeepSeek 官方 API」：✅ 视觉图片块与工具调用均走 `api.deepseek.com/chat/completions`
- 红线「电脑操作可中断、高风险先确认」：✅ 确认暂停与热键中止闭环；⚠️ R-2 为 open_app 路径旁路
- 红线「热键与开始/结束音效」：✅ 确认录音沿用同一热键与音效
- computer-use.md：⚠️ R-1/R-2；先截图再操作、坐标校验、唯一 `assess_risk`、否定词优先确认语义、步数/超时、不落盘截图均满足
- ui.md：✅ acting 子框 detail + 键帽 hint、错误双行、HUD 不抢焦点/鼠标穿透、token 复用既有值
- 通用 comments：✅ 新增代码无流程溯源注释；commit：✅ 均带 `[computer-use]` 前缀

## 试过的攻击面
- 高风险旁路：隐晦描述、输入中文/英文关键字、`rm -rf`、`shutdown`、Shift+Delete、终端应用（发现 R-2）；确认否定词「不要/取消/确认取消/不行」均拒绝
- 状态机：确认等待时按热键走录音确认而非中止；执行中按热键递增轮次并取消；`computer_wait` 可被取消事件立即唤醒；截图前非 wait/finish 动作被拒
- 异常路径：截图失败/锁屏/UAC、TTS 询问失败、确认录音过短、确认等待 shutdown、模型参数 JSON 非法、未知工具、执行层后端异常、最大步数、超时
- 真实契约：工具消息带图片块被官方 API 接受；合成截图坐标映射准确；真机截图 PNG 105 KB 在限制内
- 安全：截图只发 DeepSeek 官方 API、不落盘；HUD 鼠标穿透不抢焦点；密钥仅在 .env
- 未发现 P0

## 非阻塞观察
- P2 多显示器：`ScreenCapture` 取 mss `monitors[1]`、`Executor` bounds 按 (0,0) 原点，主屏不在虚拟桌面原点或多屏时坐标会偏（去向：记入 eo/backlog.md）
- P2 确认等待无空闲超时，用户离开会一直挂起直到热键说其他内容或退出（去向：记入 eo/backlog.md）
- P2 `type_text` 剪贴板粘贴后直接返回 ok，目标应用禁止粘贴或卡顿时需靠模型下一次截图发现（去向：记入 eo/backlog.md）
