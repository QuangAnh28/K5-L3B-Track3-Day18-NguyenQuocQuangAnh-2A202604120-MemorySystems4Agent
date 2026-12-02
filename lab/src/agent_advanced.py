from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from config import LabConfig, load_config
from memory_store import (
    CompactMemoryManager, UserProfileStore, answer_from_context, estimate_tokens,
    extract_profile_updates, merge_facts, read_facts, render_facts,
)


@dataclass
class AgentContext:
    user_id: str
    memory_path: str


class AdvancedAgent:
    def __init__(self, config: LabConfig | None = None, force_offline: bool = False) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.profile_store = UserProfileStore(self.config.state_dir / "profiles")
        self.compact_memory = CompactMemoryManager(self.config.compact_threshold_tokens,
                                                   self.config.compact_keep_messages)
        self.thread_tokens = Counter()
        self.thread_prompt_tokens = Counter()
        self.thread_compactions = Counter()

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        return self._reply_offline(user_id, thread_id, message)

    def _reply_offline(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        profile = self.profile_store.read_text(user_id)
        updates = extract_profile_updates(message)
        if updates:
            facts = read_facts(profile)
            merge_facts(facts, updates)
            profile = render_facts(facts)
            self.profile_store.write_text(user_id, profile)

        # Length prefix makes the compound key unambiguous even if IDs contain punctuation.
        session = self._session_key(user_id, thread_id)
        manager = self.compact_memory
        before = manager.compaction_count(session)
        manager.append(session, "user", message)
        prompt_size = self._estimate_prompt_context_tokens(user_id, thread_id)
        response = self._offline_response(user_id, thread_id, message)
        manager.append(session, "assistant", response)
        self.thread_compactions[thread_id] += manager.compaction_count(session) - before
        self.thread_prompt_tokens[thread_id] += prompt_size
        self.thread_tokens[thread_id] += estimate_tokens(message) + estimate_tokens(response)
        return {"response": response}

    @staticmethod
    def _session_key(user_id, thread_id):
        return f"{len(user_id)}:{user_id}{thread_id}"

    def _estimate_prompt_context_tokens(self, user_id: str, thread_id: str) -> int:
        ctx = self.compact_memory.context(self._session_key(user_id, thread_id))
        return (estimate_tokens(self.profile_store.read_text(user_id)) + estimate_tokens(ctx["summary"])
                + sum(estimate_tokens(m["content"]) for m in ctx["messages"]))

    def _offline_response(self, user_id: str, thread_id: str, message: str) -> str:
        ctx = self.compact_memory.context(self._session_key(user_id, thread_id))
        return answer_from_context(message, ctx["messages"], ctx["summary"], self.profile_store.read_text(user_id))

    def _maybe_build_langchain_agent(self):
        return None

    def token_usage(self, thread_id: str) -> int:
        return self.thread_tokens[thread_id]

    def prompt_token_usage(self, thread_id: str) -> int:
        return self.thread_prompt_tokens[thread_id]

    def compaction_count(self, thread_id: str) -> int:
        return self.thread_compactions[thread_id]

    def memory_file_size(self, user_id: str) -> int:
        return self.profile_store.file_size(user_id)
