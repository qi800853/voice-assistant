# 本地开发环境

## 本机事实
- 操作系统：Windows（win32），工作目录 `C:\语音助手`
- Python 3.12.10（`python --version`）、git 2.56.1；Node 26 仅备用，本项目不使用；未安装 .NET SDK
- 尚无应用代码与依赖清单；首个 change 建立项目骨架后在此补安装与启动命令

## 配置与密钥
- 必需环境变量：`DEEPSEEK_API_KEY`；可选 `DEEPSEEK_BASE_URL`（默认 `https://api.deepseek.com`）
- 本机可放 `.env`（已 gitignore）或用户环境变量；`.env.example` 只有占位符
- 密钥不得出现在代码、文档、日志、提交历史中

## 外部 API 速查（DeepSeek 官方）
- ASR：`POST https://api.deepseek.com/v1/tools/asr`（multipart `file`，16 位 PCM WAV / Ogg Opus，≤120 秒、≤8 MiB，一次返回全文）
- TTS：`POST https://api.deepseek.com/v1/tools/tts`（JSON `text` / `voice_id` / `format`，`wav` 或 24 kHz `pcm`）
- 对话：`https://api.deepseek.com`（OpenAI 兼容），模型 `deepseek-flash`
- Computer Use：`deepseek-flash`（V4.1-Flash-1214+）支持，客户端截图与执行动作

## 起停命令
- 待补（M1 项目骨架落地后填写）
