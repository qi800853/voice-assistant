# 方案审查 — #3 设置界面与开机自启
> 结论：可进入 implement（P0 0 / P1 1）｜ 基线 1a7a720 ｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 状态 | 处置（修订方填） |
|---|---|---|---|---|---|
| P-1 | P1 | 设置窗打开或录制热键时，现有全局热键监听仍生效：按旧组合会被助手录走而非被录制框捕获，保存/取消后还可能重复注册 | §4 TODO-4 / TODO-5 | open | 建议打开设置窗时暂停 GlobalHotkey、关闭/保存后按新配置重启；录制框拿到按键前置为只读捕获，不改 AC |

## 前提核验
| 断言 | 基线 | 证据 | 判定 |
|---|---|---|---|
| 现有配置只读 .env/环境变量，无用户配置文件与 DPAPI | HEAD 1a7a720 | `src/voice_assistant/config.py` `load_settings`（load_dotenv + os.environ）；仓库无 config/autostart 模块 | 成立 |
| 全局热键硬编码 `{ctrl, shift, space}`，`_keyboard_name` 只识别三种键 | HEAD 1a7a720 | `src/voice_assistant/hotkey.py` `COMBO`、`_keyboard_name` | 成立 |
| PySide6 可做独立设置 QDialog 并在 offscreen 下测试 | HEAD 1a7a720 | `tests/test_hud.py`、`tests/test_hud_app_edges.py` 已用 Qt offscreen 运行 | 成立 |
| Windows DPAPI（CryptProtectData）与本机 `%APPDATA%` 可用 | 本机 Windows | Python 3.12 ctypes 可调 `crypt32`；环境变量 `APPDATA` 存在；M1/M2 均在本机 Windows 验证 | 成立（实施时用真机往返测试） |
| 方案 A 原型与截图存在 | HEAD 工作区 | `eo/prototype/2026-12-18-settings/variant-a-dark.html` 与 `shots/a-dark-single.png` | 成立 |
| M3 三个出口项由 #3 认领 | HEAD 工作区 | `eo/docs/milestones.md` M3 出口前三条均带（#3） | 成立 |

## 试过的攻击面
- 安全：DPAPI 密文损坏/换用户 → 降级未配置并记 warning；config.json 不落明文 Key；设置窗密码框不回显已存 Key；注册表仅 HKCU 当前用户
- 优先级冲突：真实环境变量、用户配置、仓库 .env 同时存在；dotenv 不再污染 os.environ，避免 .env 伪装成环境变量压过用户配置
- 热键：纯修饰键/无修饰键/Esc/重复修饰键拒绝；大小写与顺序归一；录制时旧全局热键误触发（发现 P-1）；旧组合与新组合切换后监听不重复
- 运行时：音量为 0/100/越界；tide/stella 非法值回退；配置保存失败/目录不存在；开机自启命令在冻结 exe 与开发态路径正确引用
- 粒度：change.md 56 行（≤60）、TODO 6 条（≤10）、OQ 3 条（≤3）；AC 均带归属与至少 2 条异常路径
- 未发现 P0：AC 均可验收、映射完整、外部前提有证据、无占位词
