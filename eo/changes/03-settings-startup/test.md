# 测试报告 — #3 设置界面与开机自启
> 结论：通过（P0 0）｜ 基线 14a16aa ｜ 更新 2026-12-18

| ID | 级别 | 失败现象 | 位置 | 状态 |
|---|---|---|---|---|
| — | — | 无失败项 | — | — |

## 补缺摘要
- 新增 `tests/test_settings_edges.py` 7 条补缺用例与验收反馈回归 1 条（总 176 条）：
  - 损坏 config.json 时 `load_settings()` 回退到项目 `.env` 且不崩溃
  - 配置目录不可创建时报 `ConfigError`；成功保存后无 `.tmp` 残留且 JSON 不含明文 Key
  - 无 `APPDATA`/环境覆盖时配置目录回退到 `~/.config/voice-assistant`
  - 热键多余空格/加号与方向键映射（`ctrl+up`、`alt+pagedown`）格式化
  - 录制框鼠标点击进入录制、纯修饰键不报错且保持录制、无修饰键主键报「修饰键」错误
  - 设置窗关闭按钮不保存、预填 tide/75%/Ctrl+Shift+F、关闭自启开关保存为 false
  - `play_effect` 按配置音量缩放真实音效字节（50% 样本 RMS 约为原值一半）
  - 热键录制框：鼠标/Tab 聚焦自动进入录制、录制中接受 ShortcutOverride、修饰键/非法组合就地提示（验收反馈 W-1）
- 审阅既有 168 条用例：断言真实、无硬编码特判、无流程溯源注释；DPAPI 真机往返在本机 Windows 通过
- 执行命令：`.venv/Scripts/python.exe -m pytest -q` → `176 passed`
- AC 覆盖：AC-2~AC-6 均有自动测试证据；AC-1、AC-7 为人工项（见 acceptance.md）
- 证据截图：`eo/changes/03-settings-startup/shots/3-settings.png`（由 `scripts/capture_settings_shot.py` 渲染）
