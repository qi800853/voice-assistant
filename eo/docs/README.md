# 语音助手：系统总览

> 只写系统**现在**是什么样。过程留在 eo/changes/，理由留在 eo/decisions.md。

## 怎么工作
常驻托盘应用（`python -m voice_assistant`）显示底部居中的深色悬浮胶囊。全局热键 `Ctrl+Shift+Space` 按下时播放开始音效并采集 16 kHz 16 位单声道 WAV，松开时播放结束音效；录音不足 0.3 秒或静音会直接提示「说话时间太短」。有效录音交给 DeepSeek ASR 转写，文本进入最近 10 轮的内存多轮上下文，再由 `deepseek-flash`（关闭思考模式）生成回答；回答经 DeepSeek TTS 合成后由可打断的播放器朗读，HUD 依次展示录音、识别、思考、播报状态与文本。播报中或生成中再次按住热键会立即中止旧轮次并开始新录音；错误显示在胶囊主行与子框，可再次长按重试。密钥只从环境变量/.env 读取，日志与界面经过脱敏。

```mermaid
flowchart LR
    HK[全局热键 Ctrl+Shift+Space] --> REC[录音 + 开始音效]
    REC -->|松开| END[结束音效] --> ASR[DeepSeek ASR]
    ASR --> LLM[deepseek-flash 对话 + 最近 10 轮上下文]
    LLM --> TTS[DeepSeek TTS]
    TTS --> PLAY[可打断播放 / HUD 胶囊文本]
```

## 模块
| 模块 | 一句话 | 详细 |
|---|---|---|
| 热键与录音 | `hotkey.py` 全局监听长按热键；`audio.py` 录音、WAV 编解码、静音判定、音效与 TTS 分片播放 | [modules/hotkey-audio.md](modules/hotkey-audio.md) |
| DeepSeek 服务 | `deepseek.py` 封装 ASR/对话/TTS、错误映射、429/503/504 重试一次 | [modules/deepseek.md](modules/deepseek.md) |
| 对话管线 | `pipeline.py` 状态机、代际隔离与打断、错误恢复；`conversation.py` 最近 10 轮内存上下文 | [modules/pipeline.md](modules/pipeline.md) |
| 桌面界面 | `hud.py` 底部深色胶囊各状态；`app.py` 托盘、信号桥与进程入口；`theme.py` token 镜像 DESIGN.md | [modules/hud.md](modules/hud.md) |
| 配置与密钥 | `config.py` 读取 .env/环境变量；`logging_setup.py` 日志与密钥脱敏 | [modules/config.md](modules/config.md) |

## 现在到哪
M1 语音对话 MVP 已归档完成（#1）：真实长按对话与托盘退出验收通过，自动 66 项测试通过。M2 电脑操作代理进行中：下一步是屏幕截图与窗口信息采集，随后接入 `deepseek-flash` Computer Use。
