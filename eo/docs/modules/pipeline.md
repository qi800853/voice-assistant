# 模块：对话管线

## 怎么工作
- `models.py` 定义状态 `idle/recording/recognizing/thinking/acting/speaking/error` 与不可变 `HudUpdate(state, transcript, answer, message, hint)`；`conversation.py` 的 `Conversation` 用 `deque(maxlen=10)` 保存「用户问题 + 回答」，无持久化。
- `pipeline.py` 的 `Pipeline` 是事件入口与状态机，由全局热键回调驱动：
  - `on_hotkey_press`：忽略重复按下；轮次号 `_generation += 1`，对旧取消事件置位并新建事件，记 `_recording=True`，发 `recording` 更新、播开始音效、启动录音（麦克风失败则发错误并复位）。
  - `on_hotkey_release`：停录音、播结束音效；若录音过短或静音，发 `error`「说话时间太短」且不调 ASR；否则起守护线程 `_run_turn`。
  - `_run_turn`：`recognizing` → `asr` → 空文本报错；`thinking`（带转写）→ `conversation.messages_for` → `chat` → 空回答报错；`_commit_turn` 在锁内且校验轮次号后写入历史；`speaking`（带转写与回答）→ `tts` → `player.play_wav(audio, cancel)`；完整播完且仍为当前轮次才发 `idle`。
- 代际隔离：`_emit_current`、`_is_current`、`_current_cancel`、`_commit_turn` 都在 `RLock` 内校验轮次号与 `_closed`；任何旧轮次的晚到结果都不更新 HUD、不写历史、不播放。`initial_update()` 在缺 Key 时返回错误状态。`shutdown()` 置取消、停止录音。

## 为什么这样
- 用递增轮次号 + 每次录音独立取消事件：满足「旧回答不覆盖新状态」与「播报中按热键立即打断」，无需取消不可中断的 HTTP 请求。
- 历史只在拿到回答后提交、失败轮次不入历史：避免把无效问答带进上下文。
- 回调 `on_update` 与录音/播放器通过构造参数注入：测试用假实现即可覆盖完整状态机，真实应用注入 Qt 信号桥。

## 取舍
- 上下文只在内存，重启即清空；最多最近 10 轮，无 token 级裁剪。
- 系统提示词固定为「简洁口语化、适合朗读、通常不超过三句话」，不开放配置。
- 出错后 HUD 停留在 `error` 直到下一次热键，不自动回 `idle`。
- 思考/识别中再次按热键会开启新一轮，但旧 HTTP 请求仍会跑到返回（结果被丢弃）。

## 会在哪里坏
- TTS 成功但音频播放失败：回答已提交进历史，界面显示错误；下一轮仍可继续。
- 旧轮次 worker 若在代际失效后仍读 `conversation.messages_for`，可能与新一轮 `add_turn` 并发迭代 deque 抛异常；异常被捕获，不写状态、不影响新轮次（观察项在 backlog）。
- `shutdown` 时正在录音的音频被丢弃、正在播的 TTS 被取消事件停止。
- 播报中按下新热键后，旧 worker 若卡在 `chat`/`tts` 网络调用，线程会驻留到请求返回或超时（daemon，不阻塞退出）。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
