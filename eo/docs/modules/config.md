# 模块：配置与密钥

## 怎么工作
- `config.py`：`load_settings(env=None, load_env_file=True)` 在未传 env 时依次找 `cwd/.env` 与仓库根 `.env`（`python-dotenv.load_dotenv(override=False)`），读取 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_TTS_VOICE`；空白 Key 视作缺失；默认值分别是 `None`、`https://api.deepseek.com`、`deepseek-flash`、`stella`，`base_url` 去掉末尾斜杠；返回不可变 `Settings`（含 `has_api_key`）。
- `logging_setup.py`：模块级 `_registered_secrets` 集合；`register_secret(api_key)` 在 `setup_logging` 与 `DeepSeekClient.__init__` 调用；`redact(text)` 先把登记过的密钥替换为 `***`，再用正则 `sk-[A-Za-z0-9_-]{8,}` 兜底替换；`RedactingFormatter.format` 对日志格式化后的最终字符串（含由 `%` 参数拼出的内容与异常堆栈）脱敏；`setup_logging` 在 `voice_assistant` logger 上挂唯一 `StreamHandler` 并 `propagate=False`；`get_logger(name)` 返回 `voice_assistant.<name>`。
- `.env` 被 `.gitignore` 忽略；`.env.example` 只保留占位符与字段名。

## 为什么这样
- 红线要求密钥不得进代码、文档、日志、提交，只能来自本机环境或 `.env`。
- 在日志 formatter 层统一脱敏，而不是只逐条改日志语句：异常堆栈、第三方库输出也能兜住。
- 正则兜底防止未登记的形似密钥文本（如测试或错误消息中）原样进日志。
- 路径兼容从仓库根或任意目录启动：cwd 找不到 `.env` 时回退到仓库根。

## 取舍
- 没有配置界面，改配置只能改 `.env` 或环境变量并重启（M3 设置界面再补）。
- `.env` 只查 cwd 与仓库根两处，不递归查找；纯内存保存脱敏表，不做磁盘加密存储。
- `redact` 会把任何符合 `sk-` + 8 位以上的字符串替换掉，可能误伤含该模式的普通文本（可接受）。

## 会在哪里坏
- 环境变量里是空白或只剩空格 → 视作未配置，启动显示「未配置 DeepSeek API Key」。
- 用户把真实 Key 误填进被跟踪的 `.env.example` → 会进 git 历史，需手工移回 `.env` 并考虑轮换（M1 验收前已发生过一次并修正）。
- 密钥被截断、URL 编码或拆成多段输出时，精确替换与 `sk-` 正则都可能匹配不到，需靠日志规范避免打印变形密钥。
- 非 editable 安装时 `project_root()` 指向 site-packages 上层，找不到仓库根 `.env`（当前开发期用 editable 安装，分发打包留 M3）。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
