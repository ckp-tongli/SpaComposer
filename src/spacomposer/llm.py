"""Small OpenAI-compatible chat client used by the planning package."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


def _messages(messages: Sequence[ChatMessage | dict]) -> list[dict[str, str]]:
    return [
        {"role": item.role, "content": item.content}
        if isinstance(item, ChatMessage)
        else {"role": str(item["role"]), "content": str(item["content"])}
        for item in messages
    ]


class OpenAIModel:
    """OpenAI-compatible backend; credentials are read from environment variables."""

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int = 2,
        **default_kwargs: object,
    ) -> None:
        from openai import OpenAI

        self.model = model
        self.max_retries = max(0, int(max_retries))
        self.default_kwargs = dict(default_kwargs)
        self.client = OpenAI(
            api_key=api_key or os.environ.get("OPENAI_API_KEY"),
            base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
            max_retries=self.max_retries,
        )

    def generate(
        self,
        messages: Sequence[ChatMessage | dict],
        stop_sequences: list[str] | None = None,
        timeout_seconds: float | None = None,
    ) -> ChatMessage:
        from openai import APIConnectionError

        deadline = time.monotonic() + timeout_seconds if timeout_seconds else None
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            remaining = deadline - time.monotonic() if deadline else None
            if remaining is not None and remaining <= 0:
                raise TimeoutError("LLM request deadline reached")
            try:
                kwargs = dict(self.default_kwargs)
                if remaining is not None:
                    kwargs["timeout"] = max(0.001, remaining)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=_messages(messages),
                    stop=stop_sequences,
                    **kwargs,
                )
                return ChatMessage(
                    role="assistant",
                    content=response.choices[0].message.content or "",
                )
            except APIConnectionError as exc:
                last_error = exc
                if attempt == self.max_retries:
                    break
                wait = min(2**attempt, max(0.0, remaining or 2**attempt))
                time.sleep(wait)
        if last_error is not None:
            raise last_error
        raise RuntimeError("LLM request failed")
