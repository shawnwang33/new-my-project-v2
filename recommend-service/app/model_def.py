from dataclasses import dataclass
from typing import Dict, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModel


@dataclass
class NRMSConfig:
    word_emb_dim: int = 768
    num_heads: int = 12


class NewsEncoder(nn.Module):
    def __init__(self, cfg: NRMSConfig):
        super().__init__()
        # Keep this exactly aligned with Kaggle training code.
        self.bert = AutoModel.from_pretrained("distilbert-base-uncased")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: [Batch, Seq_Len]
        mask = (x > 0).int()
        out = self.bert(x, attention_mask=mask).last_hidden_state
        # Use [CLS] representation.
        return out[:, 0, :]


class NRMS(nn.Module):
    def __init__(self, cfg: NRMSConfig):
        super().__init__()
        self.news_encoder = NewsEncoder(cfg)
        self.user_encoder = nn.MultiheadAttention(
            embed_dim=cfg.word_emb_dim,
            num_heads=cfg.num_heads,
            batch_first=True,
        )
        self.user_attn_dense = nn.Linear(cfg.word_emb_dim, 1)
        self.dropout = nn.Dropout(0.1)

    def forward(self, history: torch.Tensor, candidates: torch.Tensor) -> torch.Tensor:
        # history: [Batch, Hist, SeqLen]
        # candidates: [Batch, Cand, SeqLen]
        batch_size = history.shape[0]

        hist_flat = history.view(-1, history.shape[-1])
        hist_vecs = self.news_encoder(hist_flat)
        hist_vecs = hist_vecs.view(batch_size, history.shape[1], -1)

        user_out, _ = self.user_encoder(hist_vecs, hist_vecs, hist_vecs)
        user_out = self.dropout(user_out)
        u_weights = F.softmax(torch.tanh(self.user_attn_dense(user_out)), dim=1)
        user_vec = torch.sum(user_out * u_weights, dim=1)

        cand_flat = candidates.view(-1, candidates.shape[-1])
        cand_vecs = self.news_encoder(cand_flat)
        cand_vecs = cand_vecs.view(batch_size, candidates.shape[1], -1)

        scores = torch.bmm(cand_vecs, user_vec.unsqueeze(2)).squeeze(2)
        return scores


def strip_prefix_if_needed(state_dict: Dict[str, torch.Tensor], prefix: str = "module.") -> Dict[str, torch.Tensor]:
    if all(not key.startswith(prefix) for key in state_dict.keys()):
        return state_dict
    return {key[len(prefix):] if key.startswith(prefix) else key: val for key, val in state_dict.items()}


def build_model_and_load_state_dict(
    state_dict: Dict[str, torch.Tensor],
    bert_model_name: str,  # kept for compatibility with caller
    device: torch.device,
) -> Tuple[nn.Module, str]:
    del bert_model_name
    cfg = NRMSConfig()
    model = NRMS(cfg)

    clean_sd = strip_prefix_if_needed(state_dict)
    missing, unexpected = model.load_state_dict(clean_sd, strict=False)
    warning = ""
    if missing or unexpected:
        warning = (
            "state_dict loaded with key mismatch. "
            f"missing={len(missing)}, unexpected={len(unexpected)}"
        )

    model.to(device)
    model.eval()
    return model, warning
