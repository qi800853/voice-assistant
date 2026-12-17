# Voice Assistant

English | [简体中文](README.md)

[![Release](https://img.shields.io/github/v/release/qi800853/voice-assistant?style=flat-square&color=7DD3FC)](https://github.com/qi800853/voice-assistant/releases/latest)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%2064--bit-0078D6?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)

[![Download v0.1.0](https://img.shields.io/badge/Download-v0.1.0_Windows_Installer-7DD3FC?style=for-the-badge&logo=github&logoColor=0B1224)](https://github.com/qi800853/voice-assistant/releases/latest)

**Download**: [v0.1.0 Windows installer](https://github.com/qi800853/voice-assistant/releases/download/v0.1.0/VoiceAssistant-Setup-0.1.0.exe) · [All releases](https://github.com/qi800853/voice-assistant/releases/latest)

A **Windows voice assistant** and **computer use** desktop agent powered by **DeepSeek** (ASR + LLM + TTS), built with **PySide6**: **push-to-talk** voice chat, on-screen automation with voice confirmation, and a one-click Windows **installer**. Hold the hotkey (default `Ctrl+Shift+Space`, configurable), speak, and release to hear a spoken answer; you can also ask it to look at the screen, click, and type to complete tasks on your computer. High-risk actions trigger a voice confirmation first, and you can interrupt at any time with the hotkey.

> Requires your own DeepSeek API Key. Speech and model capabilities use only the official DeepSeek API (internet connection required). Windows 10/11 64-bit only.

**Highlights**
- **One-sentence voice conversation**: Hold the hotkey, speak, release, and the assistant recognizes, answers, and reads the reply aloud. Press the hotkey again while thinking or speaking to interrupt immediately
- **Computer use that can see the screen**: Say "帮我打开记事本并输入今天的待办" (open Notepad and type today's to-do list) and it takes screenshots, clicks, and types while the capsule shows every step in real time
- **High-risk voice confirmation**: Deleting files, sending messages, paying/ordering, submitting forms, shutting down/restarting, or installing software triggers a voice confirmation first; say "确认" (confirm) while holding the hotkey to proceed, or abort at any time
- **Dark settings window**: DPAPI-encrypted DeepSeek API Key, voice and sound-volume controls, arbitrary recorded hotkey, and one-click start-on-login
- **One-click installer and local logs**: Chinese setup wizard, per-user install without admin rights, optional keep/delete of settings and logs on uninstall, plus local 1 MB × 3 redacted logs openable from the tray

## Preview

<p align="center">
  <img src="docs/assets/preview-speaking.png" width="49%" alt="Voice chat: bottom floating capsule shows transcript and answer">
  <img src="docs/assets/preview-computer-use.png" width="49%" alt="Computer use: capsule sub-panel shows each step">
</p>
<p align="center">
  <img src="docs/assets/preview-confirm.png" width="49%" alt="High-risk action: voice confirmation prompt">
  <img src="docs/assets/preview-settings.png" width="49%" alt="Dark single-column settings window">
</p>

> UI notes: bottom dark floating capsule (listening / recognizing / thinking / acting / speaking / error), high-risk confirmation prompt, and dark single-column settings window.

## Installation (for non-developers)

1. Run the installer: `dist/installer/VoiceAssistant-Setup-0.1.0.exe` (or the file with the same name in the release package).
2. Follow the Chinese setup wizard and click "Next" (下一步). The default install location is `%LOCALAPPDATA%\Programs\VoiceAssistant`, **per-user and without administrator privileges**.
3. Optionally check "Create a desktop shortcut" (创建桌面快捷方式). After installation, launch it from the desktop, Start menu, or `VoiceAssistant.exe` in the install directory.
4. After first launch, right-click the "语" icon in the system tray → "Settings…" (设置…), enter your DeepSeek API Key, and click "Save" (保存设置).

A shorter quick-start guide is included as `使用说明.txt` in the install directory.

## Initial Setup

Right-click the "语" tray icon → "Settings…" (设置…) to open the dark settings window:

| Item | Description |
|---|---|
| DeepSeek API Key | Saved to `%APPDATA%\VoiceAssistant\config.json` and encrypted with Windows DPAPI (only the current Windows user can decrypt it). The `DEEPSEEK_API_KEY` environment variable still takes precedence |
| Voice | `stella` (female) / `tide` (male) |
| Sound effect volume | 0–100, affects only the start/end sound effects; click "Preview" (试听) to test |
| Push-to-talk hotkey | Click the recorder box, then press a new combination (at least one Ctrl/Alt/Shift modifier + a main key; Esc cancels recording) |
| Start automatically on login | Writes a per-user startup entry so the app runs in the tray after Windows login |

After saving, the voice, sound effect volume, and hotkey take effect immediately without restarting. Only a single instance of the app can run.

## Usage

- **Voice Q&A**: Hold the hotkey (default `Ctrl+Shift+Space`) until you hear the start sound, speak, then release to hear the end sound. The bottom capsule shows "Listening…" → "Recognizing…" → "Thinking…" and displays your transcript and the answer while reading it aloud. Pressing the hotkey again while thinking or speaking interrupts immediately.
- **Computer Use**: Say commands such as "帮我打开记事本并输入今天的待办" ("Open Notepad and type today's to-do list"). The assistant takes a screenshot, opens the app, clicks, and types; the capsule sub-panel shows every step in real time, and the result is reported with voice and text when finished.
- **High-risk confirmation**: Actions such as deleting files, paying/ordering, sending messages, submitting forms, shutting down/restarting, or installing software trigger a voice prompt and show "Confirmation required: …". Hold the hotkey and say "确认" (confirm) to proceed, or say "取消" (cancel) or anything else to skip. Pressing the hotkey while an action is executing aborts it immediately.
- **Regular Q&A** never triggers computer operations.

## Data and Logs

- Settings file: `%APPDATA%\VoiceAssistant\config.json` (`api_key_enc` is a DPAPI ciphertext; no plaintext key is stored).
- Local logs: `%APPDATA%\VoiceAssistant\logs\voice-assistant.log`, rotated at 1 MB × 3 files, UTF-8 Chinese text, automatically redacted (API keys never appear).
- The tray right-click menu includes "Open Log Folder" (打开日志文件夹) to open the log directory directly.
- Precedence: real environment variables > user settings saved in the settings window > `.env` in the current or install directory (for development/advanced users only).
- Recordings, text, and necessary screenshots are sent only to the official DeepSeek API; screenshots are not persisted to disk.

## Uninstall and Cleanup

1. Uninstall "语音助手" (Voice Assistant) from Windows "Settings → Apps → Installed apps", or use the Start menu uninstall entry.
2. Uninstalling automatically removes program files and the auto-start registry entry, and asks in Chinese whether to also delete user settings and logs (including the encrypted API Key). Choose "No" (否) to keep them so settings remain available after reinstallation; choose "Yes" (是) to delete `%APPDATA%\VoiceAssistant`.
3. Manual cleanup: delete the entire `%APPDATA%\VoiceAssistant` folder.

## Common Errors and Troubleshooting

| Message | What to do |
|---|---|
| 未配置 DeepSeek API Key (DeepSeek API Key not configured) | Tray → "Settings…" → enter the key and save |
| API Key 无效或已过期 (API Key invalid or expired) | Check the key again in the settings window |
| DeepSeek 账户余额不足 (Insufficient DeepSeek balance) | Top up your DeepSeek account and try again |
| 没有权限使用该服务 (No permission to use the service) | Check your DeepSeek account permissions |
| 请求太频繁 / 服务繁忙 / 响应超时 (Rate limited / busy / timeout) | Try again later; the app retries once automatically |
| 说话时间太短 / 没有识别到语音 (Speech too short / no speech recognized) | Hold the hotkey, finish speaking, then release; move closer to the microphone and retry |
| 无法访问麦克风 / 无法播放音频 (Cannot access microphone / audio playback failed) | Check whether the recording or playback device is in use by another app |
| 当前桌面被锁屏或 UAC 提示占用 (Desktop locked or blocked by a UAC prompt) | Unlock the PC or handle the UAC prompt manually, then try again |
| 热键不生效 (Hotkey does not work) | It may conflict with another app or system shortcut; record a new combination in the settings window |

## Run from Source and Development

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
# Create .env in the project root and set DEEPSEEK_API_KEY=sk-...
.venv/Scripts/python.exe -m voice_assistant
.venv/Scripts/python.exe -m pytest -q
```

Build the installer (requires Inno Setup 6 installed; `ISCC.exe` must be available on PATH or in the default location):

```bash
.venv/Scripts/python.exe scripts/build_dist.py      # PyInstaller directory build -> dist/VoiceAssistant/
.venv/Scripts/python.exe scripts/smoke_frozen.py    # Launch packaged exe with isolated config dir and check local logs
.venv/Scripts/python.exe scripts/build_installer.py # Inno Setup installer -> dist/installer/VoiceAssistant-Setup-0.1.0.exe
```

- `dist/` and `build/` are not committed; `.env`, `config.json`, and logs are never bundled into the installer.
- Development rules and workflow docs: `AGENTS.md`, `DESIGN.md`, `eo/docs/README.md`; local environment details: `eo/handbook/deploy/local-dev.md`. (Most internal docs are written in Chinese.)

## License

This project is released under the [MIT License](LICENSE), copyright (c) 2026 qi800853. You may use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the software, including for commercial purposes, provided the copyright and permission notices are retained in all copies or substantial portions. The software is provided "as is", without warranty of any kind.

Third-party dependencies (PySide6, sounddevice, numpy, httpx, pynput, mss, pyautogui, pyperclip, and others) remain under their respective licenses.

