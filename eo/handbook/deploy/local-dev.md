# 本地开发环境

## 本机事实
- 操作系统：Windows（win32），工作目录 `C:\语音助手`
- Python 3.12.10、uv 0.13.16、git 2.56.1；Node 26 仅备用，本项目不使用；未安装 .NET SDK
- 虚拟环境 `.venv/`（不入库），已安装依赖见 `pyproject.toml`（PySide6、sounddevice、numpy、httpx、python-dotenv、pynput、mss、pyautogui、pyperclip、pytest）

## 安装与配置
```bash
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
cp .env.example .env   # 在 .env 中填入真实的 DEEPSEEK_API_KEY
```
- 必需环境变量：`DEEPSEEK_API_KEY`；可选 `DEEPSEEK_BASE_URL`（默认 `https://api.deepseek.com`）、`DEEPSEEK_MODEL`（默认 `deepseek-flash`）、`DEEPSEEK_TTS_VOICE`（默认 `stella`）
- `.env` 已 gitignore；`.env.example` 只放占位符；密钥不得出现在代码、文档、日志、提交历史中
- 用户配置：`%APPDATA%\VoiceAssistant\config.json`（音色、音效音量、热键、DPAPI 加密的 `api_key_enc`）；`VOICE_ASSISTANT_CONFIG_DIR` 可重定向（测试/隔离用）
- 本地日志：`%APPDATA%\VoiceAssistant\logs\voice-assistant.log`（1MB×3 轮转，UTF-8，脱敏；`VOICE_ASSISTANT_LOG_DIR` 可重定向）
- 优先级：真实环境变量 > 用户配置 > 仓库 `.env`
- 开机自启：`HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 的 `VoiceAssistant` 值；单实例：命名互斥量 `Local\VoiceAssistantSingleInstance`

## 起停与验证
```bash
.venv/Scripts/python.exe -m voice_assistant          # 启动托盘 + 底部胶囊 HUD
.venv/Scripts/python.exe -m pytest -q                # 单元测试
.venv/Scripts/python.exe scripts/capture_hud_shots.py --out eo/changes/02-computer-use/shots --prefix 2  # 渲染 HUD 八状态截图
.venv/Scripts/python.exe scripts/capture_settings_shot.py  # 渲染设置窗截图
.venv/Scripts/python.exe scripts/build_dist.py      # PyInstaller 目录产物 -> dist/VoiceAssistant/
.venv/Scripts/python.exe scripts/smoke_frozen.py    # 隔离配置目录启动打包 exe 并检查本地日志
.venv/Scripts/python.exe scripts/build_installer.py # Inno Setup 安装包 -> dist/installer/VoiceAssistant-Setup-0.1.0.exe
```
- 退出：右键系统托盘图标 →「退出语音助手」
- 热键：按住 `Ctrl+Shift+Space` 说话，松开结束；播报中再次按下会打断朗读并开始新一轮录音
- 电脑操作：同一热键说「帮我打开记事本并输入今天的待办」进入操作循环；操作中再按热键会中止并开始新录音；高风险动作会播放语音询问，按住热键说「确认」继续、说其他内容取消
- 截图/键鼠依赖 Windows 桌面会话；pyautogui 默认启用左上角 FailSafe，鼠标移到屏幕左上角会抛出异常并转为可读错误
- 构建产物 `dist/`、`build/` 已 gitignore；安装包当前用户安装到 `%LOCALAPPDATA%\Programs\VoiceAssistant`，卸载会清理自启项并中文询问是否删除 `%APPDATA%\VoiceAssistant`（默认保留）

## 外部 API 速查（DeepSeek 官方）
- ASR：`POST /v1/tools/asr`（multipart `file`，16 位 PCM WAV / Ogg Opus，≤120 秒、≤8 MiB，一次返回全文）
- TTS：`POST /v1/tools/tts`（JSON `text` / `voice_id` / `format`，`wav` 或 24 kHz `pcm`，响应为音频字节流）
- 对话：`POST /chat/completions`（OpenAI 兼容），模型 `deepseek-flash`，`thinking.type=disabled` 关闭思考
- Computer Use：`deepseek-flash`（V4.1-Flash-1214+）支持，客户端截图与执行动作
