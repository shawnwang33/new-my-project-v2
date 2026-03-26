from typing import Iterable, List, Optional


def safe_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    return str(value).strip()


def build_news_text(title: Optional[str], summary: Optional[str], content: Optional[str]) -> str:
    t = safe_text(title)
    s = safe_text(summary)
    c = safe_text(content)

    if s:
        body = s
    else:
        body = c[:400]

    text = f"{t} [SEP] {body}".strip()
    return text if text else "empty news"


def truncate_history(history_ids: Iterable[int], max_len: int) -> List[int]:
    values = [int(x) for x in history_ids if x is not None]
    if len(values) <= max_len:
        return values
    return values[-max_len:]
