# 模块：桌面界面

## 怎么工作
- `theme.py` 存一组与 `DESIGN.md` 数值一致的 token（颜色、圆角、字号、间距、动效间隔）；`hud.py` 的 `HudWindow` 是不激活、鼠标穿透的置顶无边框窗口（`FramelessWindowHint | WindowStaysOnTopHint | Tool | WindowDoesNotAcceptFocus | WindowTransparentForInput` + `WA_TranslucentBackground` + `WA_ShowWithoutActivating`）。
- 布局为垂直排列三块：胶囊 `QFrame#hudPill`（状态点、`WaveBars` 音量条、`Spinner`、状态文字、录音计时器、键帽提示）、子框 `QLabel#hudSub`（思考态转写、错误态下一步提示、`acting` 态当前动作/等待确认文案，长文本换行）、回答卡 `QFrame#hudAnswerCard`（播报头部、引用、回答正文、页脚）。
- `apply_update(HudUpdate)` 根据状态切显隐与文案、按状态套内联样式、启停波纹/旋转器动画；`_relayout()` 调整尺寸后 `_reposition()` 用主屏 `availableGeometry` 水平居中、距可用区底边 56px 放置。
- `app.py` 的 `main()` 组装：`QApplication` → `HudWindow` → `_UiBridge.updated`（`Signal(object)`，`QueuedConnection` 连到 `hud.apply_update`）→ `Pipeline(on_update=bridge.updated.emit)` → `GlobalHotkey` → 托盘 `QSystemTrayIcon`（代码绘制「语」图标，右键菜单「退出语音助手」连 `app.quit`）→ `aboutToQuit` 里停热键、关管线、隐藏托盘。启动时先 `apply_update(pipeline.initial_update())`，缺 Key 直接显示红色错误胶囊与配置提示。

## 为什么这样
- 底部深色胶囊是用户从两版对比原型中选定的方案 A。
- 不抢焦点与鼠标穿透：悬浮提示不能打断用户正在进行的输入或点击；电脑操作与语音确认的提示也沿用 HUD 文本而非弹窗。
- `acting` 态沿用既有 `thinking` 边框与子框样式，胶囊显示「正在操作…」，子框显示 `detail`、键帽位显示 `hint`（可中断或确认指引），不新增视觉 token。
- 跨线程更新走 Qt 队列信号：热键回调与对话 worker 都在后台线程，直接改控件不安全。
- 胶囊圆角取 22px：Qt 样式表圆角大于控件半高时整个圆角静默失效，22px 在六状态高度下均生效。
- 错误原因放胶囊主行、下一步放子框：避免长配置说明把胶囊撑到屏幕宽度之外。

## 取舍
- HUD 完全不可点击，没有界面按钮（停止/重试都靠热键与下一次对话）。
- 样式全部在 `hud.py` 内联生成，不使用单独的 .qss 文件；动画只有波纹与旋转器，无状态淡入淡出。
- 固定定位在主屏底部，不跟随鼠标所在显示器。
- 托盘图标由 `QPainter` 运行时绘制，不引入图片资源。

## 会在哪里坏
- 多显示器时 HUD 只在主屏出现（已记 backlog）。
- 思考态的长问题子框未开启换行，超宽会被裁切（已记 backlog）。
- 修改圆角/字号后若半径超过控件半高，圆角会失效而不会报错。
- `QT_QPA_PLATFORM=offscreen` 下 Qt 没有字体库，中文渲染为方块；自动测试只断言文本与控件状态，截图脚本改用 `windows` 平台渲染。
- 系统托盘不可用时只记 warning，HUD 与热键仍工作，但用户没有退出入口（需任务管理器结束）。

## 答辩记录
| 日期 | 范围 | 讲对 | 漏掉 | 讲错 → 已弄懂 |
|---|---|---|---|---|
