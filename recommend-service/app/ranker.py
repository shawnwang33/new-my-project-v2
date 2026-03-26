from typing import List

import torch

from app.config import settings
from app.preprocess import build_news_text, truncate_history
from app.schemas import CandidateNews, RankItem


class Ranker:
    def __init__(self, model: torch.nn.Module, tokenizer, news_index: dict[int, str]):
        self.model = model
        self.tokenizer = tokenizer
        self.news_index = news_index
        self.device = torch.device(settings.device)

    def _history_texts(self, history_news_ids: List[int]) -> List[str]:
        ids = truncate_history(history_news_ids, settings.max_history_len)
        texts = [self.news_index.get(int(news_id), "empty news") for news_id in ids]
        if not texts:
            texts = ["empty news"]
        return texts

    def _candidate_texts(self, candidate_news: List[CandidateNews]) -> List[str]:
        return [build_news_text(item.title, item.summary, item.content) for item in candidate_news]

    def rank(self, history_news_ids: List[int], candidate_news: List[CandidateNews], top_k: int) -> List[RankItem]:
        if not candidate_news:
            return []

        history_texts = self._history_texts(history_news_ids)
        cand_texts = self._candidate_texts(candidate_news)

        hist_enc = self.tokenizer(
            history_texts,
            truncation=True,
            padding="max_length",
            max_length=settings.max_news_len,
            return_tensors="pt",
        )
        cand_enc = self.tokenizer(
            cand_texts,
            truncation=True,
            padding="max_length",
            max_length=settings.max_news_len,
            return_tensors="pt",
        )

        history_ids = hist_enc["input_ids"].unsqueeze(0).to(self.device)  # [1, H, L]
        cand_ids = cand_enc["input_ids"].unsqueeze(0).to(self.device)  # [1, C, L]

        with torch.no_grad():
            scores = self.model(history_ids, cand_ids)  # [1, C]
            scores = scores.squeeze(0).detach().cpu().float().tolist()

        ranked = sorted(
            [
                RankItem(newsId=int(candidate_news[idx].id), score=float(scores[idx]))
                for idx in range(len(candidate_news))
            ],
            key=lambda x: x.score,
            reverse=True,
        )
        top_k = max(1, min(int(top_k), settings.max_topk))
        return ranked[:top_k]
