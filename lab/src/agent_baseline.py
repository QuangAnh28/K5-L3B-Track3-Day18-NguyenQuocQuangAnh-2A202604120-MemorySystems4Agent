from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from config import LabConfig, load_config
from memory_store import answer_from_context, estimate_tokens
from model_provider import build_chat_model, message_text, input_tokens_from_usage


@dataclass
class SessionState:
    messages: list[dict[str, str]] = field(default_factory=list)
    token_usage: int = 0
    prompt_tokens_processed: int = 0


class BaselineAgent:
    def __init__(self, config: LabConfig | None = None, force_offline: bool = False) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.sessions: dict[tuple[str, str], SessionState] = {}
        self.model = self._maybe_build_langchain_agent()

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        return self._respond((user_id, thread_id), message, self.model)

    def _reply_offline(self, thread_id: str, message: str) -> dict[str, Any]:
        return self._respond(("", thread_id), message)

    def _maybe_build_langchain_agent(self):
        if self.config.live_mode and not self.force_offline:
            return build_chat_model(self.config.model)
        return None

    def _respond(self, key: tuple[str, str], message: str, model=None) -> dict[str, Any]:
        state = self.sessions.setdefault(key, SessionState())
        messages = [*state.messages, {"role": "user", "content": message}]
        result = {}
        if model is None:
            response = answer_from_context(message, messages)
        else:
            reply = model.invoke(messages)
            response = message_text(reply)
            result["provider_input_tokens"] = input_tokens_from_usage([reply])
        state.prompt_tokens_processed += sum(estimate_tokens(m["content"]) for m in messages)
        state.messages = messages
        state.messages.append({"role": "assistant", "content": response})
        state.token_usage += estimate_tokens(message) + estimate_tokens(response)
        return {"response": response, **result}

    def token_usage(self, thread_id: str) -> int:
        return sum(s.token_usage for (_, thread), s in self.sessions.items() if thread == thread_id)

    def prompt_token_usage(self, thread_id: str) -> int:
        return sum(s.prompt_tokens_processed for (_, thread), s in self.sessions.items() if thread == thread_id)

    def compaction_count(self, thread_id: str) -> int:
        return 0

    def memory_file_size(self, user_id: str) -> int:
        return 0
