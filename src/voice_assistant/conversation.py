"""多轮对话上下文：只保留最近 MAX_TURNS 轮，仅内存保存。"""

from __future__ import annotations

from collections import deque

MAX_TURNS = 10
SYSTEM_PROMPT = (
    "你是一个 Windows 桌面语音助手。回答使用简体中文，简洁口语化、适合直接朗读，"
    "通常不超过三句话；不确定的信息要坦诚说明。"
)


class Conversation:
    def __init__(self, max_turns: int = MAX_TURNS):
        self._max_turns = max_turns
        self._turns: deque[tuple[str, str]] = deque(maxlen=max_turns)

    def __len__(self) -> int:
        return len(self._turns)

    def messages_for(self, user_text: str, system_prompt: str | None = None) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt or SYSTEM_PROMPT}]
        for user, assistant in self._turns:
            messages.append({"role": "user", "content": user})
            messages.append({"role": "assistant", "content": assistant})
        messages.append({"role": "user", "content": user_text})
        return messages

    def add_turn(self, user_text: str, answer: str) -> None:
        self._turns.append((user_text, answer))
