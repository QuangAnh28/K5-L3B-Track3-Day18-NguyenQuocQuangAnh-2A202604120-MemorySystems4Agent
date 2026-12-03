from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config
from memory_store import CompactMemoryManager, UserProfileStore, estimate_tokens
import pytest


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


def test_profile_preserves_line_endings(tmp_path):
    store = UserProfileStore(tmp_path)
    block = "Tên\r\nNơi ở"
    original = block + "\n" + block
    path = store.write_text("mai", original)
    assert store.read_text("mai") == original
    assert store.edit_text("mai", block, "Tên mới")
    assert path.read_bytes() == ("Tên mới\n" + block).encode()


def test_zero_recent_preserves_current_prompt(tmp_path):
    cfg = replace(make_config(tmp_path), compact_keep_messages=0, compact_threshold_tokens=1)
    agent = AdvancedAgent(cfg, True)
    question = "Bạn có thể nhắc lại tên mình không?"
    agent.reply("mai", "long", question)
    ctx = agent.compact_memory.context(agent._session_key("mai", "long"))
    assert ctx["messages"] == [] and question in ctx["summary"]
    assert agent.prompt_token_usage("long") == estimate_tokens(question)


@pytest.mark.parametrize(("message", "expected"), [
    ("Mình không còn sống ở Huế nữa, giờ sống ở Đà Lạt.", "Đà Lạt"),
    ("Tôi ở Huế, nhưng nay sống tại Bắc Ninh.", "Bắc Ninh"),
    ("Bạn nhớ giúp mình xem mình ở Hà Nội hay Huế nhé.", "Huế"),
    ("Mình ở Hà Nội hai ngày để gặp khách hàng.", "Huế"),
    ("Mình ở Hải Phòng vài đêm.", "Huế"),
    ("Hôm nay mình ở Hà Nội để tham dự hội thảo.", "Huế"),
    ("Sáng nay tôi đang ở Bắc Ninh, để gặp đoàn khảo sát.", "Huế"),
    ("Mình ở Hà Nội để xem triển lãm.", "Huế"),
    ("Bạn có nhớ mình sống ở Đà Nẵng không", "Huế"),
    ("Bạn còn nhớ tôi ở Bắc Ninh không nhỉ.", "Huế"),
    ("Mình sống ở Đà Nẵng đúng không.", "Huế"),
    ("Trước đây mình sống ở Bắc Ninh.", "Huế"),
    ("Hôm nay mình đã chuyển đến Đà Lạt để sống gần gia đình.", "Đà Lạt"),
    ("Mình sống ở Đà Lạt, nhưng hôm nay mình ở Hà Nội để tham dự hội thảo.", "Đà Lạt"),
])
def test_residence_after_restart(tmp_path, message, expected):
    cfg = make_config(tmp_path)
    agent = AdvancedAgent(cfg, True)
    agent.reply("mai", "first", "Mình đang sống ở Huế.")
    agent.reply("mai", "first", message)
    restarted = AdvancedAgent(cfg, True)
    assert restarted.reply("mai", "fresh", "Mình sống ở đâu?")["response"] == f"- Nơi ở hiện tại: {expected}"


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


def test_compact_assistant_reference_survives():
    manager = CompactMemoryManager(8, 1)
    manager.append("support", "assistant", "Mã tham chiếu của đơn hàng là QK42.")
    manager.append("support", "user", "Cảm ơn.")
    ctx = manager.context("support")
    assert ctx["compactions"] == 1 and "QK42" in ctx["summary"]
    assert ctx["messages"] == [{"role": "user", "content": "Cảm ơn."}]


def test_transient_location_and_joke_after_restart(tmp_path):
    cfg = make_config(tmp_path)
    agent = AdvancedAgent(cfg, True)
    for text in ("Mình sống ở Huế. Mình làm giáo viên.", "Hôm nay mình ở Hà Nội để họp với nhóm.",
                 "Mình làm bác sĩ, nói đùa thôi."):
        agent.reply("mai", "old", text)
    answer = AdvancedAgent(cfg, True).reply("mai", "fresh", "Mình sống ở đâu và làm nghề gì?")["response"]
    assert "Huế" in answer and "giáo viên" in answer
    assert "Hà Nội" not in answer and "bác sĩ" not in answer


@pytest.mark.parametrize("threshold,expected", [(0.3, "Lào Cai"), (0.7, "Huế")])
def test_bonus_confidence(tmp_path, threshold, expected):
    cfg = replace(make_config(tmp_path), confidence_threshold=threshold)
    agent = AdvancedAgent(cfg, True)
    agent.reply("mai", "one", "Tôi sống ở Huế.")
    agent.reply("mai", "one", "Tôi có thể chuyển đến Lào Cai.")
    answer = AdvancedAgent(cfg, True).reply("mai", "two", "Tôi sống ở đâu?")["response"]
    print(f"B1 threshold={threshold} fresh recall={answer}")
    assert answer.endswith(expected)


@pytest.mark.parametrize("days,refresh,remember", [(0, False, True), (7, False, False), (7, True, True)])
def test_bonus_decay(tmp_path, monkeypatch, days, refresh, remember):
    monkeypatch.setenv("LAB_PREFERENCE_TTL_DAYS", str(days))
    cfg = make_config(tmp_path)
    agent = AdvancedAgent(cfg, True)
    agent.clock = lambda: 0
    agent.reply("mai", "one", "Tôi tên là An. Đồ uống yêu thích là trà sen.")
    if refresh:
        agent.clock = lambda: 5 * 86400
        agent.reply("mai", "five", "Đồ uống yêu thích là trà sen.")
    restarted = AdvancedAgent(cfg, True)
    restarted.clock = lambda: 8 * 86400
    answer = restarted.reply("mai", "eight", "Tên mình và đồ uống yêu thích là gì?")["response"]
    print(f"B2 ttl_days={days} reconfirm_day_5={refresh} day_8={answer!r}")
    assert "An" in answer and ("trà sen" in answer) == remember
    assert ("trà sen" in restarted.profile_store.read_text("mai")) == remember
