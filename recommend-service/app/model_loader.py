import json
import os
from dataclasses import dataclass
from typing import Dict, List

import torch
from transformers import AutoTokenizer

from app.config import settings
from app.model_def import build_model_and_load_state_dict
from app.preprocess import build_news_text


@dataclass
class LoadedArtifacts:
    model: torch.nn.Module | None
    tokenizer: AutoTokenizer | None
    news_index: Dict[int, str]
    model_loaded: bool
    detail: str


def _load_news_index(path: str) -> Dict[int, str]:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        rows: List[dict] = json.load(f)
    result: Dict[int, str] = {}
    for row in rows:
        try:
            news_id = int(row.get("id"))
        except Exception:
            continue
        text = build_news_text(row.get("title"), row.get("summary"), row.get("content"))
        result[news_id] = text
    return result


def load_artifacts() -> LoadedArtifacts:
    # tokenizer can come from local directory or huggingface model name
    tokenizer_source = settings.tokenizer_dir if os.path.isdir(settings.tokenizer_dir) else settings.bert_model_name
    try:
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_source)
    except Exception as exc:
        return LoadedArtifacts(None, None, {}, False, f"tokenizer load failed: {exc}")

    if not os.path.exists(settings.model_path):
        return LoadedArtifacts(None, tokenizer, {}, False, f"model file not found: {settings.model_path}")

    try:
        obj = torch.load(settings.model_path, map_location=settings.device)
        if isinstance(obj, dict):
            if "state_dict" in obj:
                state_dict = obj["state_dict"]
            elif "model_state_dict" in obj:
                state_dict = obj["model_state_dict"]
            else:
                state_dict = obj
        else:
            state_dict = obj.state_dict()
    except Exception as exc:
        return LoadedArtifacts(None, tokenizer, {}, False, f"model load failed: {exc}")

    try:
        device = torch.device(settings.device)
        model, warn = build_model_and_load_state_dict(
            state_dict=state_dict, bert_model_name=settings.bert_model_name, device=device
        )
    except Exception as exc:
        return LoadedArtifacts(None, tokenizer, {}, False, f"model build failed: {exc}")

    news_index = _load_news_index(settings.news_index_path)
    detail = "ok" if not warn else warn
    return LoadedArtifacts(model, tokenizer, news_index, True, detail)
