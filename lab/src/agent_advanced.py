from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from copy import deepcopy
import json
import os
import time
from typing import Any

from config import LabConfig, load_config
from memory_store import (
    CompactMemoryManager, UserProfileStore, answer_from_context, estimate_tokens,
    accepted_updates, merge_facts, read_facts, render_facts,
)
from model_provider import build_chat_model, input_tokens_from_usage, message_text


PREFERENCES = {"favorite_drink", "favorite_food", "interests", "response_style"}
STAMP_PREFIX = "<!-- last-confirmed "


def active_profile(stored, updates, now, ttl):
    """Keep confirmation times in User.md, but expose only the active facts to the model."""
    body, separator, tail = stored.partition("\n" + STAMP_PREFIX)
    stamps = json.loads(tail.removesuffix(" -->")) if separator else {}
    facts = read_facts(body)
    if ttl:
        for key in PREFERENCES & facts.keys():
            # Legacy facts get one full observation window when decay is first enabled.
            if now - stamps.setdefault(key, now) >= ttl:
                del facts[key]
                del stamps[key]
    merge_facts(facts, updates)
    if ttl or stamps:
        stamps.update({key: now for key in PREFERENCES & updates.keys()})
    visible = render_facts(facts) if facts or read_facts(body) else body
    disk = visible
    if stamps:
        disk += "\n" + STAMP_PREFIX + json.dumps(stamps, sort_keys=True) + " -->"
    return visible, disk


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
        self.preference_ttl = float(os.getenv("LAB_PREFERENCE_TTL_DAYS", "0")) * 86400
        if self.preference_ttl < 0:
            raise ValueError("LAB_PREFERENCE_TTL_DAYS must be nonnegative")
        self.clock = time.time
        self.model = self._maybe_build_langchain_agent()

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        return self._respond(user_id, thread_id, message, self.model)

    def _reply_offline(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        return self._respond(user_id, thread_id, message, None)

    def _respond(self, user_id, thread_id, message, model):
        stored = self.profile_store.read_text(user_id)
        updates = accepted_updates(message, self.config.confidence_threshold)
        profile, disk = active_profile(stored, updates, self.clock(), self.preference_ttl)
        # Length prefix makes the compound key unambiguous even if IDs contain punctuation.
        session = self._session_key(user_id, thread_id)
        manager = self.compact_memory
        before = manager.compaction_count(session)
        # Stage a single thread so an unavailable provider cannot leave a half-turn.
        staged = CompactMemoryManager(manager.threshold_tokens, manager.keep_messages,
                                      {session: deepcopy(manager.context(session))})
        ctx = staged.context(session)
        if staged.keep_messages > 0:
            staged.append(session, "user", message)
            prompt_messages = ctx["messages"]
        else:
            # The current question must reach the model in full, even with zero retained messages.
            prompt_messages = [*ctx["messages"], {"role": "user", "content": message}]
        prompt_size = estimate_tokens(profile) + estimate_tokens(ctx["summary"])
        prompt_size += sum(estimate_tokens(m["content"]) for m in prompt_messages)
        result = {}
        if model is None:
            response = answer_from_context(message, prompt_messages, ctx["summary"], profile)
        else:
            system = ("Answer briefly using the current user profile, then thread history. "
                      "If the information is missing, say so.\nProfile:\n" + profile
                      + "\nEarlier thread summary:\n" + ctx["summary"])
            reply = model.invoke([{"role": "system", "content": system}, *prompt_messages])
            response = message_text(reply)
            result["provider_input_tokens"] = input_tokens_from_usage([reply])
            prompt_size += estimate_tokens(system) - estimate_tokens(profile) - estimate_tokens(ctx["summary"])
        if staged.keep_messages <= 0:
            staged.append(session, "user", message)
        staged.append(session, "assistant", response)
        if disk != stored:
            self.profile_store.write_text(user_id, disk)
        manager.state[session] = ctx
        self.thread_compactions[thread_id] += manager.compaction_count(session) - before
        self.thread_prompt_tokens[thread_id] += prompt_size
        self.thread_tokens[thread_id] += estimate_tokens(message) + estimate_tokens(response)
        return {"response": response, **result}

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
        if self.config.live_mode and not self.force_offline:
            return build_chat_model(self.config.model)
        return None

    def token_usage(self, thread_id: str) -> int:
        return self.thread_tokens[thread_id]

    def prompt_token_usage(self, thread_id: str) -> int:
        return self.thread_prompt_tokens[thread_id]

    def compaction_count(self, thread_id: str) -> int:
        return self.thread_compactions[thread_id]

    def memory_file_size(self, user_id: str) -> int:
        return self.profile_store.file_size(user_id)
