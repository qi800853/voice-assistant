"""热键配置：规范化、校验、格式化与组合键拆分。"""

from __future__ import annotations

DEFAULT_HOTKEY = "ctrl+shift+space"
MODIFIER_ORDER = ("ctrl", "alt", "shift")
MODIFIER_ALIASES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "ctl": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "alt": "alt",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
}
SPECIAL_KEYS = {
    "space": "space",
    "spacebar": "space",
    "tab": "tab",
    "enter": "enter",
    "return": "enter",
    "backspace": "backspace",
    "delete": "delete",
    "del": "delete",
    "esc": "esc",
    "escape": "esc",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "home": "home",
    "end": "end",
    "pageup": "pageup",
    "pagedown": "pagedown",
    "insert": "insert",
}
FUNCTION_KEYS = {f"f{i}": f"f{i}" for i in range(1, 13)}
DISPLAY_NAMES = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "space": "Space",
    "tab": "Tab",
    "enter": "Enter",
    "backspace": "Backspace",
    "delete": "Delete",
    "esc": "Esc",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "home": "Home",
    "end": "End",
    "pageup": "PageUp",
    "pagedown": "PageDown",
    "insert": "Insert",
}


class HotkeyConfigError(ValueError):
    pass


def parse_hotkey(value: str) -> tuple[frozenset[str], str]:
    raw = str(value or "").replace(" ", "+")
    tokens = [token.strip().lower() for token in raw.split("+") if token.strip()]
    if not tokens:
        raise HotkeyConfigError("热键不能为空")
    modifiers: set[str] = set()
    main_key: str | None = None
    for token in tokens:
        if token in MODIFIER_ALIASES:
            modifiers.add(MODIFIER_ALIASES[token])
            continue
        canonical = SPECIAL_KEYS.get(token) or FUNCTION_KEYS.get(token)
        if canonical is None and len(token) == 1 and token.isascii() and token.isalnum():
            canonical = token
        if canonical is None:
            raise HotkeyConfigError(f"不支持的按键：{token}")
        if main_key is not None and main_key != canonical:
            raise HotkeyConfigError("只能包含一个主键")
        main_key = canonical
    if not modifiers:
        raise HotkeyConfigError("热键需至少包含 Ctrl、Alt、Shift 中一个修饰键")
    if main_key is None:
        raise HotkeyConfigError("热键需包含一个主键（如 Space、字母或数字）")
    if main_key == "esc":
        raise HotkeyConfigError("Esc 用于取消录制，不能作为热键")
    return frozenset(modifiers), main_key


def normalize_hotkey(value: str) -> str:
    modifiers, main_key = parse_hotkey(value)
    return "+".join([modifier for modifier in MODIFIER_ORDER if modifier in modifiers] + [main_key])


def format_hotkey(value: str) -> str:
    modifiers, main_key = parse_hotkey(value)
    names = [DISPLAY_NAMES[modifier] for modifier in MODIFIER_ORDER if modifier in modifiers]
    names.append(DISPLAY_NAMES.get(main_key, main_key.upper()))
    return " + ".join(names)


def combo_keys(value: str) -> frozenset[str]:
    modifiers, main_key = parse_hotkey(value)
    return frozenset(set(modifiers) | {main_key})
