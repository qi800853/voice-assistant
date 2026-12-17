# 模块：配置与密钥

## 怎么工作
- `config.py`：`load_settings()` 未传 `env` 时按「真实环境变量 > 用户配置 `%APPDATA%\VoiceAssistant\config.json` > 仓库 `.env`」合并；`.env` 用 `dotenv_values` 读取不写入 `os.environ`；配置目录可被 `VOICE_ASSISTANT_CONFIG_DIR` 或参数覆盖。`load_user_config()` 读取音色/音量/热键并解密 `api_key_enc`，损坏或非法值记 warning 后逐项回退默认（密文失败→未配置、未知音色→stella、越界音量→夹紧、非法热键→默认）；`save_user_config()` 校验后原子写临时文件并 `os.replace`，`api_key` 为 None 时保留既有密文。
- `dpapi.py`：`protect_text`/`unprotect_text` 通过 ctypes 调 `CryptProtectData`/`CryptUnprotectData`（`CRYPTPROTECT_UI_FORBIDDEN`、当前用户绑定），密文 base64 存 `api_key_enc`；失败抛 `DpapiError`。
- `logging_setup.py`：模块级 `_registered_secrets` 集合；`register_secret(api_key)` 在 `setup_logging`、`DeepSeekClient.__init__/set_api_key` 调用；`redact(text)` 先把登记过的密钥替换为 `***`，再用正则 `sk-[A-Za-z0-9_-]{8,}` 兜底替换；`RedactingFormatter.format` 对日志最终字符串（含 `%` 参数与异常堆栈）脱敏；`setup_logging` 在 `voice_assistant` logger 上挂唯一 `StreamHandler` 并 `propagate=False`；`get_logger(name)` 返回 `voice_assistant.<name>`。
- `.env` 被 `.gitignore` 忽略；`.env.example` 只保留占位符与字段名；`config.json` 只存 DPAPI 密文。

## 为什么这样
- 红线要求密钥不得进代码、文档、日志、提交；DPAPI 绑定当前 Windows 用户，配置文件被复制到其他账户也无法解密。
- 优先级让设置窗保存的 Key/音色覆盖仓库 `.env`（开发机无需改 `.env`），真实环境变量仍可做部署级覆盖；`dotenv_values` 避免 `.env` 伪装成进程环境变量。
- 在日志 formatter 层统一脱敏，第三方库输出与异常堆栈也能兜住；正则兜底防止未登记密钥文本泄漏。

## 取舍
- 设置窗不支持清除已保存 Key（只能覆盖；清空需删 `config.json`）；`base_url`/`model` 只由 `.env`/环境变量配置，不进设置窗。
- DPAPI 绑定当前用户：服务账户/其他 Windows 用户运行需重新填写 Key。
- `redact` 会把任何符合 `sk-` + 8 位以上的字符串替换掉，可能误伤含该模式的普通文本（可接受）。
- 配置只在启动/保存时读取；外部直接改 `config.json` 需重启助手才生效。

## 会在哪里坏
- 环境变量里是空白或只剩空格 → 视作未配置，启动显示缺 Key 提示。
- 用户把真实 Key 误填进被跟踪的 `.env.example` → 会进 git 历史，需手工移回 `.env` 并考虑轮换（M1 验收前发生过一次并修正）。
- `config.json` 密文被换账户/改坏 → 解密失败按未配置处理并记 warning，不崩溃；`%APPDATA%` 不可写 → 保存抛 `ConfigError` 在设置窗显示。
- 密钥被截断、URL 编码或拆成多段输出时，精确替换与 `sk-` 正则都可能匹配不到，需靠日志规范避免打印变形密钥。
- 非 editable 安装时 `project_root()` 指向 site-packages 上层，找不到仓库根 `.env`（打包在 #4 处理，用户配置目录不受影响）。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
