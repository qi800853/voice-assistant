# 语音助手

简体中文 | [English](README.en.md)

面向 Windows 桌面用户的语音对话助手：按住 `Ctrl+Shift+Space`（可改）说一句话，松开即得到 DeepSeek 的语音回答；也可以让助手看屏、点击、输入，替你在电脑上完成任务。高风险动作执行前会先语音询问，随时可按热键打断。

> 需要自备 DeepSeek API Key，语音与模型能力全部走 DeepSeek 官方 API（需联网）；只支持 Windows 10/11 64 位。

## 安装（非开发者）

1. 运行安装程序：`dist/installer/VoiceAssistant-Setup-0.1.0.exe`（或分发包中的同名文件）。
2. 按中文向导点「下一步」；默认安装到 `%LOCALAPPDATA%\Programs\VoiceAssistant`，**仅当前用户、无需管理员权限**。
3. 可勾选「创建桌面快捷方式」；完成后从桌面、开始菜单或安装目录的 `VoiceAssistant.exe` 启动。
4. 首次启动后，右键系统托盘「语」图标 →「设置…」，填入你的 DeepSeek API Key，点「保存设置」。

更精简的随包说明见安装目录下的 `使用说明.txt`。

## 首次配置

右键托盘「语」图标 →「设置…」打开深色设置窗：

| 项 | 说明 |
|---|---|
| DeepSeek API Key | 保存到 `%APPDATA%\VoiceAssistant\config.json`，使用 Windows DPAPI 加密（仅当前 Windows 用户可解密）；环境变量 `DEEPSEEK_API_KEY` 仍优先 |
| 朗读音色 | `stella`（女声）/ `tide`（男声） |
| 音效音量 | 0–100，只影响开始/结束提示音，可点「试听」 |
| 长按说话热键 | 点击录制框后按新组合（需至少一个 Ctrl/Alt/Shift 修饰键 + 主键，Esc 取消录制） |
| 开机自动启动 | 写入当前用户启动项，登录 Windows 后自动在托盘运行 |

保存后音色、音效音量、热键立即生效，无需重启；程序只允许运行一个实例。

## 使用方法

- **语音问答**：长按热键（默认 `Ctrl+Shift+Space`）听到开始音效后说话，松开听到结束音效；底部胶囊依次显示「正在听…」「正在识别…」「正在思考…」并展示你的话与回答，同时朗读回答。播报或思考中再按热键会立即打断。
- **电脑操作**：说「帮我打开记事本并输入今天的待办」等指令，助手会截图看屏、打开应用、点击并输入，胶囊子框实时显示每一步动作，结束后用语音与文字汇报。
- **高风险确认**：删除文件、支付/下单、发送消息、提交表单、关机/重启、安装软件等动作会先语音询问并显示「需要确认：…」；此时按住热键说「确认」才执行，说「取消」或其他内容则不执行。操作执行中再按热键可立即中止。
- **普通问答**不会触发电脑操作。

## 数据与日志

- 设置文件：`%APPDATA%\VoiceAssistant\config.json`（`api_key_enc` 为 DPAPI 密文，不含明文 Key）。
- 本地日志：`%APPDATA%\VoiceAssistant\logs\voice-assistant.log`，按 1MB×3 轮转，UTF-8 中文，自动脱敏（不会出现 API Key）。
- 托盘右键菜单「打开日志文件夹」可直接打开日志目录。
- 优先级：真实环境变量 > 用户配置（设置窗保存）> 当前目录或安装目录的 `.env`（仅供开发/高级用户）。
- 录音、文本与必要截图只发给 DeepSeek 官方 API，截图不长期落盘。

## 卸载与清理

1. 在 Windows「设置 → 应用 → 已安装的应用」中卸载「语音助手」，或使用开始菜单卸载入口。
2. 卸载会自动移除程序文件与开机自启注册表项，并用中文询问是否同时删除用户设置与日志（含加密保存的 API Key）：选「否」保留，重新安装后配置仍可用；选「是」删除 `%APPDATA%\VoiceAssistant`。
3. 手动清理：删除 `%APPDATA%\VoiceAssistant` 整个目录即可。

## 常见错误与处理

| 提示 | 处理 |
|---|---|
| 未配置 DeepSeek API Key | 托盘 →「设置…」填入 Key 并保存 |
| API Key 无效或已过期 | 在设置窗重新检查 Key |
| DeepSeek 账户余额不足 | 到 DeepSeek 平台充值后再试 |
| 没有权限使用该服务 | 检查 DeepSeek 账号权限 |
| 请求太频繁 / 服务繁忙 / 响应超时 | 稍后再试，程序会自动重试一次 |
| 说话时间太短 / 没有识别到语音 | 按住热键把话说完再松开，靠近麦克风重试 |
| 无法访问麦克风 / 无法播放音频 | 检查录音或播放设备是否被其他程序占用 |
| 当前桌面被锁屏或 UAC 提示占用 | 先解锁电脑或手动处理 UAC 提示后再操作 |
| 热键不生效 | 可能与其他软件或系统快捷键冲突，在设置窗重新录制 |

## 从源码运行与开发

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
# 在项目根目录创建 .env 并填入 DEEPSEEK_API_KEY=sk-...
.venv/Scripts/python.exe -m voice_assistant
.venv/Scripts/python.exe -m pytest -q
```

构建安装包（需要 Inno Setup 6，已安装并可在 PATH 或默认目录找到 `ISCC.exe`）：

```bash
.venv/Scripts/python.exe scripts/build_dist.py      # PyInstaller 目录产物 -> dist/VoiceAssistant/
.venv/Scripts/python.exe scripts/smoke_frozen.py    # 隔离目录启动打包 exe 并检查本地日志
.venv/Scripts/python.exe scripts/build_installer.py # Inno Setup 安装包 -> dist/installer/VoiceAssistant-Setup-0.1.0.exe
```

- `dist/`、`build/` 不入库；`.env`、`config.json`、日志不会被打进安装包。
- 开发约束与流程文档见 `AGENTS.md`、`DESIGN.md`、`eo/docs/README.md`；本地环境细节见 `eo/handbook/deploy/local-dev.md`。
