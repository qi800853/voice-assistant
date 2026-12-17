# 代码审查 — #3 设置界面与开机自启
> 结论：有保留通过（P1 1）｜ 基线 18e1f13..7aff769（含 [settings-startup] 提交至 7aff769）｜ 第 1 轮 ｜ 更新 2026-12-18

| ID | 级别 | 摘要 | 位置 | 根因 | 状态 |
|---|---|---|---|---|---|
| R-1 | P1 | 环境变量 DEEPSEEK_API_KEY 已设置时，设置窗仍允许输入新 Key：保存后内存 client 立即换用新 Key 并写 config，但重启后环境变量按优先级又覆盖它，出现「改了 Key 重启却变回去」的不一致 | `src/voice_assistant/app.py` `save_settings`、`settings_ui.py` Key 输入区 | implementation | open |

## AC 覆盖
| AC | 结果 | 依据 |
|---|---|---|
| AC-1 | ⚠️ 待人工 | 设置窗/保存回调/热更新/单实例已实现；真实改设置重启与新热键验收见 acceptance.md |
| AC-2 | ✅ | `tests/test_settings.py`、`tests/test_settings_edges.py`：DPAPI 往返、config 无明文、密文损坏降级、环境变量>用户配置>.env、损坏配置回退 .env |
| AC-3 | ✅ | `tests/test_settings.py`、`tests/test_settings_ui.py`、`tests/test_settings_edges.py`：规范化/拒绝非法组合、录制框键盘/鼠标/Esc/非法键、`set_hotkey` 切换 |
| AC-4 | ✅（记 R-1 场景外） | `client.set_voice_id` 后 TTS 请求 `voice_id=tide`；`apply_wav_volume` 0–100 夹紧与 `play_effect` 缩放真实音效；app 保存回调热更新（端到端由 AC-1/AC-7 人工覆盖） |
| AC-5 | ✅ | 自启假注册表开关/失败提示、冻结与开发命令；真实命名互斥量互斥与释放复核；真实注册表由人工可选验证 |
| AC-6 | ✅ | `tests/test_settings.py` 401/402/403/404/500 文案与 hint；`tests/test_settings_ui.py` 空 Key/录制中/保存异常提示且不关闭 |
| AC-7 | ⚠️ 待人工 | `shots/3-settings.png` 与 offscreen 控件测试；观感/听感人工过目见 acceptance.md |

## 硬约束核对
- 红线「密钥不进代码/日志/提交」：✅ `config.json` 仅存 DPAPI 密文（测试断言无明文）；`redact` 覆盖新 Key；仓库扫描无明文
- 红线「只用 DeepSeek 官方 API」：✅ 仅更新错误码映射与 `set_api_key`/`set_voice_id`，无新外部依赖
- 红线「热键与结束/开始音效」：✅ 默认组合保留，音效音量缩放不作用于 TTS 朗读
- ui.md：✅ 设置窗 token 全部来自 `theme.py` 的 `SETTINGS_*`/DESIGN.md Settings Window 节；可正常聚焦；打开期间暂停热键、关闭后按新配置重启（P-1 已修复）
- voice.md：✅ 配置优先级、热键规范化、音量 0–100、错误码提示与文档一致
- 通用 comments：✅ 新增代码无流程溯源注释；commit：✅ 均带 `[settings-startup]` 前缀

## 试过的攻击面
- 密钥与配置：DPAPI 往返、损坏密文/非法 JSON/非法字段降级、无 APPDATA 回退、`.env` 不污染环境变量、保存时无新 Key 保留旧密文、无 `.tmp` 残留
- 热键：纯修饰键、无修饰键、Esc、多主键、不支持键、大小写/顺序/空格/加号、pynput 字母/数字/功能键枚举；录制中保存被拦；设置窗期间暂停监听
- 设置窗：密码回显隐藏、占位符随来源变化、tide 预选、音量标签实时更新、试听回调、关闭按钮/取消不保存、保存异常在窗内显示、录制未完成拦截
- 开机自启与单实例：假注册表开关/异常、冻结 exe 与开发 pythonw 命令、互斥量第二实例失败/释放后再获取
- 错误提示：401/402/403/404/500 各自原因与 hint；音频样本 0/50/100/越界缩放
- 未发现 P0

## 非阻塞观察
- P2 录制框无法可靠捕获系统级组合键（如 Alt+F4、Ctrl+Tab 会被系统/焦点遍历拦截），Win 键不支持；需在提示中保持「Ctrl/Alt/Shift + 主键」范围（去向：记入 eo/backlog.md）
- P2 开机自启先于配置保存执行：若随后写 `config.json` 失败，注册表状态已改变（去向：记入 eo/backlog.md）
- P2 第二个实例静默退出（仅日志），可考虑托盘提示或唤醒已有实例（去向：记入 eo/backlog.md）
- P2 环境变量来源时 Key 输入区可禁用以避免 R-1，另设置窗不支持清除已保存 Key（去向：记入 eo/backlog.md）
