from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from vi_text import normalize_text, split_sentences


PROFILE_FIELDS = {
    "name": "Tên", "location": "Nơi ở hiện tại", "profession": "Nghề nghiệp hiện tại",
    "response_style": "Style trả lời mong muốn", "interests": "Mối quan tâm kỹ thuật",
    "favorite_drink": "Đồ uống yêu thích", "favorite_food": "Món ăn yêu thích", "pet": "Thú cưng",
}


def estimate_tokens(text: str) -> int:
    return (len(text.strip()) + 3) // 4


@dataclass
class UserProfileStore:
    root_dir: Path

    def path_for(self, user_id: str) -> Path:
        if not user_id or "/" in user_id or "\\" in user_id or user_id in {".", ".."}:
            raise ValueError("Invalid user ID")
        # Keep common lowercase IDs readable. The reserved prefix separates encoded IDs.
        slug = user_id
        if (not re.fullmatch(r"[a-z0-9_-]{1,80}", slug) or slug.startswith("id-")
                or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", slug)):
            slug = "id-" + sha256(user_id.encode()).hexdigest()
        path = self.root_dir / slug / "User.md"
        if not path.resolve().is_relative_to(self.root_dir.resolve()):
            raise ValueError("Profile outside root directory")
        return path

    def read_text(self, user_id: str) -> str:
        path = self.path_for(user_id)
        return path.read_bytes().decode("utf-8") if path.exists() else ""

    def write_text(self, user_id: str, content: str) -> Path:
        path = self.path_for(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as output:
            temp = Path(output.name)
            output.write(content.encode("utf-8"))
        try:
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        return path

    def edit_text(self, user_id: str, search_text: str, replacement: str) -> bool:
        content = self.read_text(user_id)
        if not search_text or search_text not in content:
            return False
        self.write_text(user_id, content.replace(search_text, replacement, 1))
        return True

    def file_size(self, user_id: str) -> int:
        path = self.path_for(user_id)
        return path.stat().st_size if path.exists() else 0


PERSON = r"(?:mình|tôi|tớ)"
PATTERNS = {
    "name": rf"(?:{PERSON} tên (?:là )?|tên {PERSON} là )(.+?)(?:,| và |$)",
    "profession": rf"(?:{PERSON} (?:đang )?làm (?:nghề )?|và đang làm |nghề(?: nghiệp)? (?:của {PERSON} |hiện tại |thì )?(?:vẫn )?là )(.+?)(?:,| cho | chứ |$)",
    "response_style": r"(?:muốn (?:bạn |câu |style )?trả lời |hãy trả lời |muốn câu trả lời )(.*)",
    "interests": rf"{PERSON} (?:vẫn |đang )?(?:quan tâm (?:nhiều )?(?:đến|tới)|thích) (.+)",
    "favorite_drink": r"đồ uống yêu thích (?:của (?:mình|tôi) )?là (.+)",
    "favorite_food": r"món ăn yêu thích (?:của (?:mình|tôi) )?là (.+)",
    "pet": rf"{PERSON} nuôi (.+)",
}
QUERY = {
    "name": r"\btên\b", "location": r"nơi ở|ở đâu|sống|còn ở",
    "profession": r"nghề|công việc", "response_style": r"trả lời|phong cách|style",
    "interests": r"quan tâm|sở thích", "favorite_food": r"món ăn|món ruột",
    "favorite_drink": r"đồ uống|thức uống", "pet": r"nuôi|thú cưng",
}


def is_question(sentence: str) -> bool:
    text = sentence.strip().rstrip(".!").strip()
    # Vietnamese yes/no questions often omit the final question mark in chat.
    if re.search(r"\b(?:không|chưa)(?: (?:nhỉ|vậy|ạ|nhé))?$", text, re.I):
        if re.search(r"\b(?:có|liệu|bạn (?:còn )?(?:nhớ|biết))\b", text, re.I):
            return True
    return bool(re.search(
        r"\?|^(?:bạn (?:có thể )?|hãy )?(?:nhắc lại|nhớ lại|kiểm tra|xác nhận|nhớ giúp|cho biết).{0,35}\bxem\b"
        r"|\bnhắc lại giúp|^(?:nhắc lại style|tóm tắt ngắn về|bạn có thể nhắc)"
        r"|\b(?:là gì|ở đâu|tên gì|nghề gì|(?:đúng|phải) không)\b|(?: hay | hay là ).+không$",
        text, re.I))


RESIDENCE = re.compile(
    rf"(?:\b{PERSON}\s+(?:hiện |vẫn |đang |đã )?|^(?:(?:còn )?(?:bây giờ|giờ|nay|hiện tại) |hiện ))"
    r"(?:chuyển (?:sang |đến |về |tới ))?(?:sinh sống |sống )?(?:ở|tại) (.+)"
    r"|(?:nơi ở hiện tại là |\b(?:mình|tôi|tớ) (?:đã |vừa )?chuyển (?:đến|về|tới) )(.+)", re.I)
VISIT = re.compile(
    r"\b(?:đi họp|để họp|công tác|du lịch|dự họp|gặp khách|gặp đối tác|tham quan|ghé thăm)\b"
    r"|\b(?:\d+|một|hai|ba|vài|mấy) (?:ngày|đêm|tuần)(?!\s+(?:nay|rồi))\b", re.I)
TEMPORARY_CONTEXT = re.compile(
    r"\b(?:(?:hôm|sáng|trưa|chiều|tối|tuần) (?:nay|qua)|cuối tuần|tạm thời|để|tham dự)\b", re.I)
PAST_RESIDENCE = re.compile(r"\b(?:trước đây|trước kia|ngày xưa|hồi trước|đã từng|từng sống)\b", re.I)


def residence_update(sentence: str) -> str | None:
    result = None
    # Keep purpose phrases attached to the location they qualify, including after a comma.
    sentence = re.sub(r",\s*(?=để\b)", " ", sentence, flags=re.I)
    for clause in re.split(r"\s*[,;]\s*(?:nhưng\s+)?|\s+(?:nhưng|chứ|dù)\s+", sentence, flags=re.I):
        match = RESIDENCE.search(clause)
        if not match or VISIT.search(clause) or PAST_RESIDENCE.search(clause):
            continue
        group = 1 if match[1] else 2
        declaration = clause[match.start():match.start(group)]
        explicit_home = re.search(r"\b(?:sống|chuyển|nơi ở)\b", declaration, re.I)
        if not explicit_home and TEMPORARY_CONTEXT.search(clause):
            continue
        value = re.split(r"\s+(?:và|trong|để)\s+", match[group], maxsplit=1, flags=re.I)[0]
        if not re.search(r"\b(?:hay|hoặc)\b", value, re.I):
            result = value.strip()
    return result


def extract_profile_updates(message: str) -> dict[str, str]:
    return accepted_updates(message, 0.7)


def accepted_updates(message: str, threshold: float) -> dict[str, str]:
    """Filter each statement independently, before it can overwrite a stable value."""
    if not 0 <= threshold <= 1:
        raise ValueError("Confidence threshold must be in [0, 1]")
    facts = {}
    clauses = re.sub(r"[,;]\s*(?:nhưng\s+)?(?=(?:nghề (?:của|thật|hiện tại)|(?:mình|tôi|tớ) (?:vẫn |thực ra )))",
                     ". ", message, flags=re.I)
    for sentence in split_sentences(clauses):
        if is_question(sentence) or re.search(r"\b(?:đùa|nói giỡn|nói chơi)\b|^nếu |^ví dụ", sentence, re.I):
            continue
        tentative = re.search(r"\b(?:có lẽ|có thể|hình như|chắc là|dự định)\b", sentence, re.I)
        if threshold > (0.4 if tentative else 1.0):
            continue
        sentence = re.sub(r"\b(?:có thể|dự định) (?:sẽ )?chuyển (?:đến|tới|về) ", "sống ở ", sentence, flags=re.I)
        sentence = sentence.rstrip(".!")
        residence = residence_update(sentence)
        if residence:
            facts["location"] = residence
        for key, pattern in PATTERNS.items():
            match = re.search(pattern, sentence, re.I)
            if match:
                value = match[1].strip()
                if key == "profession" and value.startswith(("việc ", "sạch ")):
                    continue
                if key == "interests" and re.match(r"(?:tin|kiểu|cách) này\b", value, re.I):
                    continue
                facts[key] = value
        change = re.search(r"không còn làm .+?,\s*(?:giờ|nay) (?:mình )?chuyển sang (.+)", sentence, re.I)
        if change:
            facts["profession"] = change[1]
    return facts


def render_facts(facts):
    return "\n".join(f"- {label}: {facts[key]}" for key, label in PROFILE_FIELDS.items() if key in facts)


def merge_facts(facts, incoming):
    """Style instructions may add format or tone while leaving earlier preferences valid."""
    for key, value in incoming.items():
        if key == "response_style" and key in facts:
            parts = facts[key].split(" / ")
            if value not in parts:
                parts.append(value)
            value = " / ".join(parts[-4:])
        facts[key] = value


def read_facts(text):
    lines = dict(line[2:].split(": ", 1) for line in text.splitlines()
                 if line.startswith("- ") and ": " in line)
    return {key: lines[label] for key, label in PROFILE_FIELDS.items() if label in lines}


def answer_from_context(message, messages, summary="", profile=""):
    if not is_question(message) and not message.casefold().startswith("nhắc lại"):
        return "Đã nhận thông tin."
    facts = read_facts(summary)
    for item in messages:
        if item["role"] == "user":
            merge_facts(facts, extract_profile_updates(item["content"]))
    facts.update(read_facts(profile))
    selected = {key: facts[key] for key, pattern in QUERY.items()
                if key in facts and re.search(pattern, message, re.I)}
    return render_facts(selected) or "Chưa có thông tin để trả lời."


def summarize_messages(messages: list[dict[str, str]], max_items: int = 6) -> str:
    facts = {}
    notes = []
    for item in messages:
        if item["role"] == "summary":
            facts.update(read_facts(item["content"]))
            notes.extend(line for line in item["content"].splitlines() if line.startswith("• "))
        elif item["role"] == "user":
            updates = extract_profile_updates(item["content"])
            merge_facts(facts, updates)
            if not updates:
                notes.append("• " + normalize_text(item["content"])[:64])
        elif item["role"] == "assistant" and item["content"].strip():
            notes.append("• Assistant: " + normalize_text(item["content"])[:100])
    recent_notes = list(dict.fromkeys(notes))[-max_items:] if max_items > 0 else []
    return "\n".join(filter(None, [render_facts(facts), *recent_notes]))


@dataclass
class CompactMemoryManager:
    threshold_tokens: int
    keep_messages: int
    state: dict[str, dict[str, object]] = field(default_factory=dict)

    def append(self, thread_id: str, role: str, content: str) -> None:
        ctx = self.state.setdefault(thread_id, self.context(thread_id))
        messages = ctx["messages"]
        messages.append({"role": role, "content": content})
        split = len(messages) - max(0, self.keep_messages)
        size = estimate_tokens(ctx["summary"]) + sum(estimate_tokens(m["content"]) for m in messages)
        if split > 0 and size > self.threshold_tokens:
            previous = {"role": "summary", "content": ctx["summary"]}
            ctx["summary"] = summarize_messages([previous, *messages[:split]])
            del messages[:split]
            ctx["compactions"] += 1

    def context(self, thread_id: str) -> dict[str, object]:
        return self.state.get(thread_id, {"summary": "", "messages": [], "compactions": 0})

    def compaction_count(self, thread_id: str) -> int:
        return self.context(thread_id)["compactions"]
