from __future__ import annotations

from dataclasses import dataclass, replace, astuple
import json
import argparse
from time import perf_counter
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from typing import Any
import unicodedata

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config


@dataclass
class BenchmarkRow:
    agent_name: str
    agent_tokens_only: int
    prompt_tokens_processed: int
    recall_score: float
    response_quality: float
    memory_growth_bytes: int
    compactions: int


def load_conversations(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalized(text):
    return unicodedata.normalize("NFC", text).casefold()


def hits(answer, expected):
    text = normalized(answer)
    return sum(bool(term) and normalized(term) in text for term in expected)


def recall_points(answer: str, expected: list[str]) -> float:
    count = hits(answer, expected)
    if not count:
        return 0.0
    return 1.0 if count == len(expected) else 0.5


def heuristic_quality(answer: str, expected: list[str]) -> float:
    return 5 * hits(answer, expected) / len(expected) if expected else 0.0


def run_agent_benchmark(agent_name: str, agent, conversations: list[dict[str, Any]], config) -> BenchmarkRow:
    users = {conv["user_id"] for conv in conversations}
    initial = sum(agent.memory_file_size(user) for user in users)
    threads = []
    recalls = []
    qualities = []
    for index, conv in enumerate(conversations):
        user = conv["user_id"]
        thread = f"train-{index}"
        threads.append(thread)
        for turn in conv["turns"]:
            agent.reply(user, thread, turn)
        for number, item in enumerate(conv["recall_questions"]):
            recall_thread = f"recall-{index}-{number}"
            threads.append(recall_thread)
            response = agent.reply(user, recall_thread, item["question"])["response"]
            recalls.append(recall_points(response, item["expected_contains"]))
            qualities.append(heuristic_quality(response, item["expected_contains"]))
    return BenchmarkRow(agent_name, sum(map(agent.token_usage, threads)),
                        sum(map(agent.prompt_token_usage, threads)),
                        mean(recalls) if recalls else 0, mean(qualities) if qualities else 0,
                        sum(map(agent.memory_file_size, users)) - initial,
                        sum(map(agent.compaction_count, threads)))


def format_rows(rows: list[BenchmarkRow]) -> str:
    headers = ["Agent", "Agent tokens only", "Prompt tokens processed", "Cross-session recall",
               "Response quality", "Memory growth (bytes)", "Compactions"]
    lines = [headers, ["---"] * len(headers)]
    for row in rows:
        lines.append([f"{v:.3f}" if isinstance(v, float) else str(v) for v in astuple(row)])
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-example", action="store_true",
                        help="Compare offline and configured live agents on a synthetic recall task")
    args = parser.parse_args()
    config = load_config(Path(__file__).resolve().parents[2])
    if args.live_example:
        if not config.live_mode:
            parser.error("Configure a live provider and disable LAB_FORCE_OFFLINE for this example")
        print(f"Provider={config.model.provider} model={config.model.model_name}")
        for offline in (True, False):
            for agent_type in (BaselineAgent, AdvancedAgent):
                with TemporaryDirectory() as folder:
                    cfg = replace(config, state_dir=Path(folder))
                    agent = agent_type(cfg, force_offline=offline)
                    started = perf_counter()
                    learned = agent.reply("demo", "learn", "Tôi tên là Mina.")
                    # A fresh instance and thread exercise durable memory.
                    fresh = agent_type(cfg, force_offline=offline)
                    recalled = fresh.reply("demo", "recall", "Tên mình là gì? What is my name?")
                    inputs = [turn.get("provider_input_tokens") for turn in (learned, recalled)]
                    print(f"{'offline' if offline else 'live'} {agent_type.__name__} "
                          f"seconds={perf_counter()-started:.2f} provider_input_tokens={inputs} "
                          f"recall={recall_points(recalled['response'], ['Mina'])} "
                          f"answer={recalled['response']!r}")
        return
    for name, filename in [("Standard", "conversations.json"),
                           ("Long-context stress", "advanced_long_context.json")]:
        data = load_conversations(config.data_dir / filename)
        rows = []
        for agent_type in (BaselineAgent, AdvancedAgent):
            with TemporaryDirectory() as folder:
                isolated = replace(config, state_dir=Path(folder))
                agent = agent_type(isolated, force_offline=True)
                rows.append(run_agent_benchmark(agent_type.__name__.removesuffix("Agent"), agent, data, isolated))
        print(name)
        print(format_rows(rows))
        print()


if __name__ == "__main__":
    main()
