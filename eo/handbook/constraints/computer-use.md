# 电脑操作代理：执行参数与安全边界

**何时读**：改电脑操作代理、屏幕点击/输入执行层、高风险判定与语音确认逻辑前。

## 参数
- 模型与接口：`POST /chat/completions`，模型 `deepseek-flash`，`thinking.type=disabled`；工具 `COMPUTER_TOOLS`（`src/voice_assistant/computer_agent.py`）经 OpenAI 兼容 `tools` 下发，工具名以 `computer_` 开头；动作工具均必填 `description`
- 截图与窗口：`screen.py` 用 mss 截主屏全屏 RGB PNG（data URL `data:image/png;base64,...`），ctypes 取前台窗口标题与矩形；锁屏/UAC 通过 `OpenInputDesktop` 与前台窗口标题识别（`LOCKED_MESSAGE` / `UAC_MESSAGE`）
- 坐标约定：截图像素坐标，原点左上角，范围 `0 <= x < width`、`0 <= y < height`；真机合成 1920×1080 截图验证模型返回坐标与像素一致（绿钮区域 (1480..1720, 820..920) 返回 (1600, 890)）
- 执行层：`executor.py` 经 pyautogui 做鼠标/键盘、pyperclip 剪贴板粘贴中文、`os.startfile` 打开应用；动作集 `click/double_click/right_click/move/drag/scroll/type_text/press_key/hotkey/open_app/wait`
- 高风险判定的唯一入口：`safety.py` 的 `assess_risk(action, params, description)`，代理执行任何动作（`computer_wait` 除外）前必须调用；关键字覆盖删除/清空/移除/格式化/卸载/支付/付款/下单/购买/转账/退款/发送/提交/发布/确认支付/关机/重启/注销/安装/重置/恢复出厂及对应英文，加危险 shell 命令、Shift/Ctrl+Delete 组合键、打开 cmd/powershell/regedit/taskkill；`summary` 取模型填写的 `description`
- 语音确认语义：`safety.is_confirmation(text)` 先看否定词（不/别/取消/停/否/算了/拒绝/不要）任一命中即拒绝；再匹配精确正向词（确认/确定/可以/继续/执行/好的/OK 等）或 8 字以内含「确认/确定」；空文本默认拒绝
- 循环上限：`DEFAULT_MAX_STEPS = 20`、`DEFAULT_TIMEOUT_SECONDS = 90`（`pipeline.py` 可传入覆盖）
- 自定工具动作之外的边界：未调用过成功的 `computer_screenshot` 前，除 `computer_wait` / `computer_finish` 外的动作一律返回错误要求先截图

## 规则
- 模型返回的坐标与动作参数一律先经执行层校验（范围、非空、类型），越界或非法返回 `error:` 文本给模型，不抛给用户界面
- 高风险动作必须先暂停并经语音确认：HUD 显示「需要确认：<描述>」+ 确认提示并播放 TTS 询问；按住热键说「确认」才执行；说其他内容、录音无效、麦克风失败、ASR 失败、确认提示播放失败后取消均按拒绝处理
- 确认等待期间按热键只录音收集确认短语，不中止任务；操作执行中（非确认等待）按热键立即中止循环并回到新一轮录音，之后不再执行任何键鼠动作
- 锁屏或 UAC 提示占用桌面时拒绝截图与所有动作并返回可读错误；不得尝试绕过 UAC 或登录界面
- 每步动作与结果必须经 `on_step` 上报并显示在 HUD，不得静默操作；循环达到步数/超时/模型报错/用户取消都必须收敛并给出可读总结
- 截图与屏幕文字只发往 DeepSeek 官方 API，不长期落盘；日志不得记录截图内容或敏感文本，密钥脱敏沿用 `logging_setup`

## 门禁
- `tests/test_m2_safety_executor.py`、`tests/test_m2_agent.py`、`tests/test_m2_pipeline.py` 覆盖判定、执行层、循环、确认、取消与中断；review 按上面规则逐条核对
