# 桌面界面：托盘与悬浮 HUD 的项目参数与规则

**何时读**：写界面、托盘或悬浮 HUD、改样式前。Design Token 唯一来源是仓库根 `DESIGN.md`。

## 参数
- 技术栈：Python 3.12 + PySide6（Qt）；托盘 `QSystemTrayIcon` + 无边框、置顶、不激活、鼠标穿透的悬浮 HUD
- 状态集：`idle` / `recording` / `recognizing` / `thinking` / `acting` / `speaking` / `error`，HUD 必须能区分
- 组件目录：`src/voice_assistant/hud.py`（`HudWindow` 胶囊、`WaveBars` 波纹、`Spinner` 旋转器）、`src/voice_assistant/settings_ui.py`（`SettingsDialog` 深色单列设置窗、`HotkeyRecorderEdit`）；token 常量在 `src/voice_assistant/theme.py`，数值镜像 `DESIGN.md`（HUD 与 Settings Window 两节）
- 截图/验收命令：`.venv/Scripts/python.exe scripts/capture_hud_shots.py --out eo/changes/<NN>-<slug>/shots --prefix 2` 与 `.venv/Scripts/python.exe scripts/capture_settings_shot.py` → 输出 HUD 八状态与设置窗截图
- 托盘菜单：设置… / 打开日志文件夹 / 退出语音助手；安装向导采用 Inno Setup 中文界面与当前用户安装，不新增应用内视觉 token

## 规则
- 颜色、圆角、字号、动效时长只从 `DESIGN.md` 取；改动先改 DESIGN.md 与 `theme.py` 并记 Decisions Log——保持 token 唯一来源
- HUD 不抢占键盘焦点（`Qt.WindowDoesNotAcceptFocus` + `WindowTransparentForInput` + `WA_ShowWithoutActivating`），否则会打断用户当前操作并干扰全局热键
- Qt 样式表圆角必须 ≤ 控件高度的一半，否则整框圆角静默失效（胶囊圆角因此取 22px）
- 网络与模型调用放在工作线程，UI 线程不得阻塞；跨线程更新走 Qt 信号队列连接——避免悬浮窗和托盘卡死
- 每个状态都可见且有文字兜底：错误提示必须说明原因和下一步（如密钥未配置、网络超时），错误原因在胶囊主行、下一步在下方子框
- 设置窗可正常聚焦并接受输入（只有 HUD 与确认流程不抢焦点）；设置窗打开期间必须暂停全局热键监听，关闭后按新配置重启
- 设置窗颜色、圆角、字号与按钮样式只从 `DESIGN.md` 的 Settings Window 节与 `theme.py` 的 `SETTINGS_*` token 取，不另造色值
- 录音/思考/操作/播报中必须提供可见的「可中断」提示（配合热键打断）
- `acting` 态用子框显示当前动作或等待确认文案（`HudUpdate.detail`，长文本换行）、键帽位显示 `HudUpdate.hint`（如「再按热键可打断」「按住热键说「确认」继续」）；`speaking` 回答卡沿用 M1 样式

## 门禁
- review 按上面规则逐条核对；`tests/test_hud.py` 校验窗口标志、六状态切换与底部居中；截图验收命令见上
