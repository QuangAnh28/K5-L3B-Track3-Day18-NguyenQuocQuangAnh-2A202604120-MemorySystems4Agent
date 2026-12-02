from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config
from memory_store import CompactMemoryManager, UserProfileStore


def make_config(tmp_path: Path):
    return replace(load_config(tmp_path), state_dir=tmp_path / "memory",
                   compact_threshold_tokens=80, compact_keep_messages=2)


def test_user_markdown_read_write_edit(tmp_path: Path) -> None:
    store = UserProfileStore(tmp_path)
    assert store.read_text("mai") == ""
    path = store.write_text("mai", "Hà Giang / Hà Giang")
    assert store.edit_text("mai", "Hà Giang", "Hạ Long")
    assert path.read_text(encoding="utf-8") == "Hạ Long / Hà Giang"
    assert not store.edit_text("mai", "Oslo", "Lima")
    assert store.read_text("Mai") == ""


def test_compact_trigger(tmp_path: Path) -> None:
    cfg = make_config(tmp_path)
    manager = CompactMemoryManager(cfg.compact_threshold_tokens, cfg.compact_keep_messages)
    texts = ["Tôi tên là Thu Vân.", "Ghi chú dài. " * 90, "tin gần", "tin cuối"]
    for text in texts:
        manager.append("x", "user", text)
    ctx = manager.context("x")
    assert ctx["compactions"] >= 2
    assert "Thu Vân" in ctx["summary"]
    assert [m["content"] for m in ctx["messages"]] == texts[-2:]


def test_cross_session_recall(tmp_path: Path) -> None:
    cfg = make_config(tmp_path)
    base = BaselineAgent(cfg, force_offline=True)
    advanced = AdvancedAgent(cfg, force_offline=True)
    for agent in (base, advanced):
        agent.reply("mai", "one", "Tôi đang sống ở Kon Tum.")
        agent.reply("mai", "one", "Giờ tôi đang sống ở Cao Bằng.")
    restarted = AdvancedAgent(cfg, force_offline=True)
    answer = restarted.reply("mai", "two", "Tôi sống ở đâu?")["response"]
    assert "Cao Bằng" in answer and "Kon Tum" not in answer
    assert "Cao Bằng" not in restarted.reply("an", "two", "Tôi sống ở đâu?")["response"]
    assert "Cao Bằng" not in base.reply("mai", "two", "Tôi sống ở đâu?")["response"]


def test_compact_reduces_prompt_load_on_long_thread(tmp_path: Path) -> None:
    cfg = make_config(tmp_path)
    base = BaselineAgent(cfg, force_offline=True)
    advanced = AdvancedAgent(cfg, force_offline=True)
    uncompressed = AdvancedAgent(replace(cfg, compact_threshold_tokens=10**8), force_offline=True)
    for agent in (base, advanced, uncompressed):
        for i in range(20):
            agent.reply("an", "long", f"Ngày {i}. " + "Hệ thống chạy ổn định. " * 30)
    assert advanced.compaction_count("long") > 0 == uncompressed.compaction_count("long")
    assert 0 < advanced.prompt_token_usage("long") < uncompressed.prompt_token_usage("long")
    assert advanced.prompt_token_usage("long") < base.prompt_token_usage("long")
