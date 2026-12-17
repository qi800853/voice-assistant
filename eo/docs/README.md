# 语音助手：系统总览

> 只写系统**现在**是什么样。过程留在 eo/changes/，理由留在 eo/decisions.md。
> 当前处于初始化阶段：仓库尚无应用代码，下面写的是目标架构；首个 change 落地后改写为现状。

## 怎么工作
目标架构：常驻托盘应用监听全局键盘钩子。长按 `Ctrl+Shift+Space` 开始录音并播放开始音效；松开后播放结束音效，把录到的 WAV 送 DeepSeek ASR 转写。识别文本交给 `deepseek-flash` 对话：需要操作电脑时进入 Computer Use 循环（截图 → 模型决策 → 本机执行点击/输入/滚动 → 结果回传），否则直接生成回答。回答经 DeepSeek TTS 合成后播放，悬浮 HUD 同步显示状态与文字。

```mermaid
flowchart LR
    HK[全局热键 Ctrl+Shift+Space] --> REC[录音 + 开始音效]
    REC -->|松开| END[结束音效] --> ASR[DeepSeek ASR]
    ASR --> LLM[deepseek-flash 对话]
    LLM -->|普通回答| TTS[DeepSeek TTS]
    LLM -->|需要操作电脑| CUA[Computer Use 循环: 截图→决策→本机执行]
    CUA -->|结果回传| LLM
    TTS --> PLAY[播放 / HUD 文本]
```

## 模块
| 模块 | 一句话 | 详细 |
|---|---|---|
| 热键与录音 | 全局监听长按热键、采集 16 位 PCM WAV、播放开始/结束音效 | 待建 |
| 语音服务 | DeepSeek ASR 转写、TTS 合成与播放 | 待建 |
| 对话与电脑操作 | deepseek-flash 对话与 Computer Use 代理循环 | 待建 |
| 桌面界面 | 托盘常驻 + 悬浮 HUD（状态/文本/确认） | 待建 |
| 配置与密钥 | 环境变量/.env 读取、脱敏日志 | 待建 |

## 现在到哪
M1 语音对话 MVP 进行中：下一步是建立项目骨架并打通「长按热键录音（含开始/结束音效）→ ASR → 文本回答」。
