"""高风险动作判定与语音确认语义：代理执行任何动作前的唯一安全检查。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

HIGH_RISK_KEYWORDS = (
    "删除",
    "删掉",
    "移除",
    "格式化",
    "清空",
    "卸载",
    "支付",
    "付款",
    "下单",
    "购买",
    "转账",
    "退款",
    "发送",
    "提交",
    "发布",
    "确认支付",
    "关机",
    "重启",
    "注销",
    "安装",
    "重置",
    "恢复出厂",
    "delete",
    "remove",
    "uninstall",
    "payment",
    "purchase",
    "checkout",
    "shutdown",
    "restart",
    "submit",
    "format",
)

SHELL_RISK_KEYWORDS = (
    "shutdown",
    "format ",
    "rm -rf",
    "rmdir",
    "del /",
    "remove-item",
    "reg delete",
    "taskkill",
    "net user",
    "diskpart",
    "bcdedit",
)

SYSTEM_APP_KEYWORDS = ("regedit", "cmd", "powershell", "taskkill")

POSITIVE_CONFIRMATIONS = frozenset(
    {
        "确认",
        "确认执行",
        "确定",
        "可以",
        "继续",
        "继续执行",
        "执行",
        "没问题",
        "好的",
        "好",
        "是的",
        "对",
        "嗯",
        "嗯嗯",
        "ok",
        "okay",
        "yes",
    }
)

NEGATIVE_MARKERS = ("不", "别", "取消", "停", "否", "算了", "拒绝", "不要")
PUNCTUATION = " \t\r\n。，,.!！?？~、；;：:\"'“”‘’"


@dataclass(frozen=True)
class RiskAssessment:
    risky: bool
    reason: str
    summary: str


def _stringify_params(params: dict[str, Any]) -> str:
    parts: list[str] = []
    for key, value in params.items():
        if key == "description":
            continue
        if isinstance(value, (list, tuple)):
            value = "+".join(str(item) for item in value)
        parts.append(f"{key}={value}")
    return " ".join(parts)


def assess_risk(action: str, params: dict[str, Any], description: str = "") -> RiskAssessment:
    summary = (description or "").strip() or f"{action} {_stringify_params(params)}".strip()
    action = str(action or "").strip().lower()
    haystack = f"{description} {_stringify_params(params)}".lower()
    for keyword in HIGH_RISK_KEYWORDS:
        if keyword in haystack:
            return RiskAssessment(True, f"命中高风险关键字「{keyword}」", summary)
    if action == "type_text":
        text = str(params.get("text") or "").lower()
        for keyword in SHELL_RISK_KEYWORDS:
            if keyword in text or keyword in haystack:
                return RiskAssessment(True, f"输入内容疑似危险命令「{keyword}」", summary)
    if action == "hotkey":
        keys = [str(key).strip().lower() for key in (params.get("keys") or []) if str(key).strip()]
        if "delete" in keys and any(key in keys for key in ("shift", "ctrl")):
            return RiskAssessment(True, "组合键可能永久删除内容", summary)
    if action == "open_app":
        app = str(params.get("app") or "").lower()
        for keyword in SYSTEM_APP_KEYWORDS:
            if keyword in app:
                return RiskAssessment(True, f"打开系统管理或终端程序「{keyword}」", summary)
    return RiskAssessment(False, "", summary)


def normalize_utterance(text: str) -> str:
    return "".join(ch for ch in str(text or "").strip().lower() if ch not in PUNCTUATION)


def is_confirmation(text: str) -> bool:
    norm = normalize_utterance(text)
    if not norm:
        return False
    if any(marker in norm for marker in NEGATIVE_MARKERS):
        return False
    if norm in POSITIVE_CONFIRMATIONS:
        return True
    return any(word in norm for word in ("确认", "确定")) and len(norm) <= 8
