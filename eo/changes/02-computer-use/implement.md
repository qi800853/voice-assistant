# 实现记录 — #2 电脑操作代理

> 状态：完成（自验通过，待闸门）｜ 基线 e528b37 ｜ 更新 2026-12-18

## 产物
| 模块 | 关键路径 | 说明 |
|---|---|---|
| 屏幕采集 | `src/voice_assistant/screen.py` | 主屏 mss PNG data URL、前台窗口标题/矩形、锁屏/UAC 检测 |
| 本机执行层 | `src/voice_assistant/executor.py` | pyautogui 键鼠、剪贴板粘贴中文、`os.startfile`；坐标范围校验 |
| 安全模块 | `src/voice_assistant/safety.py` | `assess_risk` 唯一高风险入口、`is_confirmation` 语音确认语义 |
| 代理循环 | `src/voice_assistant/computer_agent.py` | `COMPUTER_TOOLS` 工具集、截图→模型→执行→回传循环、步数/超时/取消、先截图再操作 |
| 工具调用客户端 | `src/voice_assistant/deepseek.py` | `chat_with_tools` 支持图片块、tools、tool_calls 解析与参数错误保留 |
| 管线路由与确认 | `src/voice_assistant/pipeline.py`、`models.py` | 首轮带工具路由；确认等待按热键录音识别确认词；执行中按热键中止；`HudUpdate.detail` |
| 界面与入口 | `src/voice_assistant/hud.py`、`app.py` | `acting` 子框显示动作/确认文案，键帽位显示可打断/确认提示；注入真实采集与执行层 |
| 测试与截图 | `tests/`（119 项）、`eo/changes/02-computer-use/shots/2-*.png` | 覆盖 AC-2~AC-6 与 M1 回归；8 个状态截图 |

## 关键取舍
- 官方未定义 Computer Use 固定工具 schema：采用标准视觉图片块 + OpenAI 兼容 function calling，自定 `computer_*` 工具并在提示词约束先截图；工具消息带图片块已真机验证
- 先截图再操作由代理强制（未成功截图前除 wait/finish 外动作返回错误），越界坐标由执行层拒绝并回传 `error:` 文本
- 高风险判定收敛到唯一 `safety.assess_risk`（P-1），关键字/危险命令/系统终端/永久删除组合键；确认否定词优先且默认拒绝
- 确认等待按热键 = 录音说确认（不递增轮次、不中止任务）；操作执行中按热键 = 立即中止并开始新录音
- `type_text` 用剪贴板粘贴并用后恢复，支持中文输入；HUD 复用方案 A 既有 token 与样式，不新增视觉方向
- 待用户裁决：无

## 自验
| AC | 命令或操作 | 结果 |
|---|---|---|
| AC-2 | `pytest tests/test_m2_agent.py tests/test_m2_pipeline.py -q` | ✅ mock 模型返回 screenshot/open_app/click/type_text，代理按序执行并把含图片块的截图结果回传，HUD 收到 acting 步骤 |
| AC-3 | `pytest tests/test_m2_safety_executor.py -q` | ✅ 11 种动作映射与后端调用；越界/空参数/未知动作返回错误不崩溃 |
| AC-4 | `pytest tests/test_m2_agent.py tests/test_m2_pipeline.py -q` | ✅ 最大步数/超时/模型结束/报错均收敛；普通问答不调工具走原链路 |
| AC-5 | `pytest tests/test_m2_pipeline.py -q` | ✅ 高风险暂停→TTS 询问+HUD 提示→语音「确认」继续执行；「取消」不执行并播报未执行 |
| AC-6 | `pytest tests/test_m2_pipeline.py tests/test_m2_agent.py -q` | ✅ 操作中按热键立即中止并回 recording、旧轮次无后续动作；UAC/锁屏返回可读结果不崩溃 |
| 真实联调 | 真机截图 → `chat_with_tools` → 模型调 `computer_screenshot` → 图片块回传 → 最终回答 | ✅ 模型正确说出前台窗口「语音助手 - CodeBuddy CN」 |
| 坐标验证 | 合成 1920×1080 截图含绿色按钮 (1480..1720, 820..920) | ✅ 模型返回 `computer_click (1600, 890, 点击右下方的绿色按钮)`，与截图像素一致（OQ-1 关闭） |
| 全量 | `.venv/Scripts/python.exe -m pytest -q` | ✅ 119 passed（含 M1 66 项回归） |
| AC-1/AC-7 | 人工验收（见 acceptance.md） | ⏳ 待用户验证 |

入口：`.venv/Scripts/python.exe -m voice_assistant`

## 偏离 change
- 无（`acting` 复用既有 token，未改 `theme.py` / `DESIGN.md`；真实坐标约定与官方工具 schema 自定已写入 computer-use.md）

## 修复回执
| 条目 | 修复位置 | 根因与修法 | 同层验证 |
|---|---|---|---|
| P-1 | `src/voice_assistant/safety.py`、`eo/handbook/constraints/computer-use.md` | 高风险判定收敛为 `assess_risk` 唯一入口，代理执行前统一调用 | `pytest -q` ✅ 119 passed |
