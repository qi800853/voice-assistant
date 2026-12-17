# 语音助手：系统总览

> 只写系统**现在**是什么样。过程留在 eo/changes/，理由留在 eo/decisions.md。

## 怎么工作
常驻托盘应用（`python -m voice_assistant`）显示底部居中的深色悬浮胶囊。全局热键 `Ctrl+Shift+Space` 按下时播放开始音效并采集 16 kHz 16 位单声道 WAV，松开时播放结束音效；录音不足 0.3 秒或静音会直接提示「说话时间太短」。有效录音交给 DeepSeek ASR 转写，文本进入最近 10 轮的内存多轮上下文，再由 `deepseek-flash`（关闭思考模式，带 `computer_*` 工具）判断：普通问答直接生成回答，需要操作电脑时进入 Computer Use 循环——`computer_screenshot` 截主屏 PNG（base64 图片块）与前台窗口信息，模型返回 click/type_text/open_app 等工具调用，执行层校验坐标后经 pyautogui/剪贴板执行并回传结果（截图以图片块随工具消息回传）；每步动作经 `acting` 状态显示在 HUD。高风险动作（删除/发送/支付/提交/关机/安装等）由 `safety.assess_risk` 判定后暂停，TTS 语音询问并在 HUD 提示，按住热键说「确认」继续、说其他内容取消；操作执行中再按热键立即中止循环并开始新录音。最终回答或操作总结经 DeepSeek TTS 合成后由可打断的播放器朗读。锁屏/UAC 时返回可读提示；密钥只从环境变量/.env 读取，日志与界面经过脱敏。

```mermaid
flowchart LR
    HK[全局热键 Ctrl+Shift+Space] --> REC[录音 + 开始音效]
    REC -->|松开| END[结束音效] --> ASR[DeepSeek ASR]
    ASR --> LLM[deepseek-flash 对话 + 最近 10 轮上下文]
    LLM -->|需要操作电脑| CUA[Computer Use 循环: 截图→模型工具调用→执行层→结果回传]
    CUA -->|高风险| CONF[语音确认: 说「确认」继续 / 其他取消]
    CONF --> CUA
    CUA -->|总结| TTS[DeepSeek TTS]
    LLM -->|普通回答| TTS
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
| 电脑操作代理 | `screen.py` 截图/窗口/UAC 检测；`executor.py` 键鼠执行层；`safety.py` 高风险判定与确认语义；`computer_agent.py` 多步工具循环 | [modules/computer-use.md](modules/computer-use.md) |
| 设置与启动 | `config.py`/`dpapi.py` 配置与密钥；`hotkey_config.py` 热键规范化；`settings_ui.py` 深色单列设置窗；`autostart.py`/`single_instance.py` 自启与单实例 | [modules/settings.md](modules/settings.md) |
| 日志与分发 | `logging_setup.py` 本地轮转脱敏日志；`packaging/` + `scripts/build_*.py` PyInstaller 与 Inno Setup 安装包；托盘「打开日志文件夹」；根 `README.md` 与使用说明 | [modules/packaging.md](modules/packaging.md) |

## 现在到哪
M1 语音对话 MVP（#1）、M2 电脑操作代理（#2）、M3 日常可用与分发（#3 设置界面与开机自启、#4 本地脱敏日志与安装包分发）全部归档完成。当前可用产物：`dist/installer/VoiceAssistant-Setup-0.1.0.exe`（可用 `scripts/build_dist.py` 与 `scripts/build_installer.py` 重建）；用户向说明见根 `README.md`；未决改进项见 `eo/backlog.md`。
