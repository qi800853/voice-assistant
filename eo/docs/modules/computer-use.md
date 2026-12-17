# 模块：电脑操作代理

## 怎么工作
- `screen.py`：`ScreenCapture.screenshot()` 用 mss 抓主屏 PNG 并生成 base64 data URL；`foreground_window()` 用 ctypes 取前台窗口标题与矩形；`blocked_reason()` 通过 `OpenInputDesktop` 与前台窗口标题识别锁屏/UAC。`Screenshot.content_blocks()` 生成 `[text, image_url]` 内容块。
- `executor.py`：`Executor.execute(action, **params)` 校验坐标在屏幕范围内后调用后端（默认 `PyAutoGuiBackend`：pyautogui 鼠标键盘、pyperclip 粘贴中文、`os.startfile` 打开应用），返回 `ExecutionResult(ok, "ok: ..."/"error: ...")`。
- `safety.py`：`assess_risk` 按关键字/危险命令/组合键/系统终端输出 `RiskAssessment(risky, reason, summary)`；`is_confirmation` 否定词优先判定语音确认。
- `computer_agent.py`：`ComputerAgent.run(task, messages, first_turn, cancel_event)` 进入循环：检查取消与超时 → 依次处理工具调用 → 追加 assistant/tool 消息 → 再调 `client.chat_with_tools`。`computer_screenshot` 返回图片块并置已截图标记；其他动作要求先截图、桌面未锁、经 `assess_risk`，高风险时回调 `confirmer(summary, reason, cancel_event)` 等语音确认，拒绝则返回「已取消操作，未执行…」；`computer_finish` 或模型纯文本结束循环并给出总结。`DEFAULT_MAX_STEPS=20`、`DEFAULT_TIMEOUT_SECONDS=90`。
- `pipeline.py`：开启电脑操作（构造时传了 `screen` 与 `executor`）时，`_run_turn` 用 `COMPUTER_SYSTEM_PROMPT` 调 `client.chat_with_tools`；无工具调用走 M1 回答路径，有工具调用则构造 `ComputerAgent` 执行，`on_step` 发 `acting` 更新，`confirmer` 走 `_request_confirmation`/`_confirm_asr` 语音确认，结束后把总结作为回答朗读。`app.py` 注入真实 `ScreenCapture` 与 `Executor(bounds_provider=screen.monitor_size)`。
- `deepseek.py`：`chat_with_tools(messages, tools)` 返回 `AssistantTurn(content, tool_calls, raw_message)`；参数 JSON 解析失败保留 `parse_error` 交由代理回填错误；沿用 `_request` 的重试与错误映射。

## 为什么这样
- 官方 Computer Use 页只说明模型能力，动作 schema 由客户端定义；所有请求仍走标准视觉图片块 + function calling，工具消息可携带图片块已真机验证。
- 先截图再操作 + 坐标范围校验 + 高风险唯一入口 `safety.assess_risk`：防模型幻觉坐标乱点与旁路绕过确认。
- 确认走语音而非弹窗：延续「不抢焦点、同一热键说话」的交互，用户无需切鼠标；HUD 同步显示确认文案。
- 确认等待与操作执行的按热键语义分开：确认等待时按键是回答确认，其余时刻按键立即中止循环，避免误取消或误执行。

## 取舍
- 只截主屏全屏，不按窗口/多屏分别采集；坐标以主屏左上角为原点（主屏位于虚拟桌面原点之外时未处理）。
- 所有动作逐条串行执行，模型一次返回多个工具调用时逐个执行并回传结果；无并发点击。
- 高风险判定是确定性关键字规则，依赖模型填写的 `description` 与输入文本，语义更隐晦的操作可能漏判；以语音确认流程和热键中断兜底。
- 不支持键盘打字前的输入法切换；`type_text` 用剪贴板粘贴并尝试恢复原剪贴板。
- 不保存操作录像或长期轨迹；仅在内存与日志步骤文本中保留动作描述。

## 会在哪里坏
- 屏幕分辨率变化后 `Executor` 通过 `bounds_provider` 每次取当前尺寸；若传入固定 bounds 可能误判越界（测试注入固定值）。
- 模型返回越界坐标 → 执行层拒绝并回 `error:`，模型可重试；若模型反复越界会耗尽步数后停止。
- 剪贴板被其他程序占用或目标应用不响应 Ctrl+V → 文字未输入但返回 ok；需要靠模型下一步截图发现并重试。
- 锁屏/UAC 时截图与动作均返回可读错误；模型可能连续尝试直到步数上限。
- 确认阶段麦克风失败/ASR 失败默认取消且不执行高风险动作；TTS 询问失败只记录 warning，HUD 文本仍提示语音确认。
- 固定词表外的高风险措辞（如英文口语 "send it"）可能不被识别；任务含大量点击时每个高风险描述都会触发确认。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
