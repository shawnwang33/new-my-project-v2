#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pymysql
import torch
import torch.nn as nn
import torch.nn.functional as F
from pymysql.cursors import DictCursor
from transformers import AutoModel, AutoTokenizer


class AdditiveAttention(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int):
        super().__init__()
        self.proj = nn.Linear(input_dim, hidden_dim)
        self.score = nn.Linear(hidden_dim, 1)

    def forward(self, x: torch.Tensor, mask: torch.Tensor | None = None) -> torch.Tensor:
        scores = self.score(torch.tanh(self.proj(x))).squeeze(-1)
        if mask is not None:
            mask = mask.bool().clone()
            all_false = mask.sum(dim=1) == 0
            if all_false.any():
                mask[all_false, 0] = True
            scores = scores.masked_fill(~mask, -1e9)
        weight = torch.softmax(scores, dim=1)
        return torch.bmm(weight.unsqueeze(1), x).squeeze(1)


class BertNrmsModel(nn.Module):
    def __init__(self, model_name: str, embed_dim: int = 128, num_heads: int = 8, train_bert: bool = False):
        super().__init__()
        self.bert = AutoModel.from_pretrained(model_name)
        if not train_bert:
            for p in self.bert.parameters():
                p.requires_grad = False

        hidden_dim = self.bert.config.hidden_size
        self.proj = nn.Linear(hidden_dim, embed_dim)

        self.news_mha = nn.MultiheadAttention(embed_dim, num_heads=num_heads, batch_first=True)
        self.news_att = AdditiveAttention(embed_dim, embed_dim)

        self.user_mha = nn.MultiheadAttention(embed_dim, num_heads=num_heads, batch_first=True)
        self.user_att = AdditiveAttention(embed_dim, embed_dim)

    def encode_news(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        seq = self.bert(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        seq = self.proj(seq)
        seq, _ = self.news_mha(seq, seq, seq, key_padding_mask=(attention_mask == 0), need_weights=False)
        vec = self.news_att(seq, attention_mask > 0)
        return F.normalize(vec, p=2, dim=1)

    def encode_user(self, hist_news_vec: torch.Tensor, hist_valid_mask: torch.Tensor) -> torch.Tensor:
        seq, _ = self.user_mha(
            hist_news_vec,
            hist_news_vec,
            hist_news_vec,
            key_padding_mask=~hist_valid_mask.bool(),
            need_weights=False,
        )
        vec = self.user_att(seq, hist_valid_mask)
        return F.normalize(vec, p=2, dim=1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build user_recommend by BERT + NRMS")

    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=3307)
    p.add_argument("--user", default="root")
    p.add_argument("--password", default="123456")
    p.add_argument("--database", default="web")
    p.add_argument("--charset", default="utf8mb4")

    p.add_argument("--model-name", default="hfl/chinese-roberta-wwm-ext")
    p.add_argument("--max-seq-len", type=int, default=32)
    p.add_argument("--max-history", type=int, default=20)
    p.add_argument("--embed-dim", type=int, default=128)
    p.add_argument("--num-heads", type=int, default=8)

    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--weight-decay", type=float, default=1e-5)
    p.add_argument("--neg-samples", type=int, default=4)
    p.add_argument("--train-bert", action="store_true")

    p.add_argument("--top-n", type=int, default=50)
    p.add_argument("--browse-weight", type=float, default=1.0)
    p.add_argument("--collect-weight", type=float, default=3.0)
    p.add_argument("--time-decay-lambda", type=float, default=0.08)

    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", default=("cuda" if torch.cuda.is_available() else "cpu"))
    return p.parse_args()


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_score(val: float, min_v: float, max_v: float) -> float:
    if max_v - min_v <= 1e-12:
        return 0.0
    return (val - min_v) / (max_v - min_v)


def behavior_weight(
    action_type: str,
    action_time: datetime | None,
    now_dt: datetime,
    browse_weight: float,
    collect_weight: float,
    decay_lambda: float,
) -> float:
    base = collect_weight if action_type == "collect" else browse_weight
    if action_time is None:
        return base
    days = max((now_dt - action_time).total_seconds() / 86400.0, 0.0)
    return base * math.exp(-decay_lambda * days)


def load_news(cursor) -> list[dict]:
    cursor.execute("select id, title, category_id, view_count from news_article where status = 1")
    return cursor.fetchall()


def load_users(cursor) -> list[int]:
    cursor.execute("select userId from `user`")
    return [int(r["userId"]) for r in cursor.fetchall()]


def load_behaviors(cursor) -> list[dict]:
    cursor.execute(
        """
        select user_id, news_id, action_type, action_time
        from (
            select b.userId as user_id, b.newsId as news_id, 'browse' as action_type, b.browseTime as action_time
            from browse b
            union all
            select c.userId as user_id, c.newsId as news_id, 'collect' as action_type, c.collectTime as action_time
            from collect c
        ) t
        order by user_id asc, action_time asc
        """
    )
    return cursor.fetchall()


def tokenize_news(tokenizer, news_list: list[dict], max_seq_len: int):
    news_id_to_row = {}
    input_ids_rows = [[0] * max_seq_len]    # row 0 padding
    attention_rows = [[0] * max_seq_len]

    for i, n in enumerate(news_list, start=1):
        text = (n["title"] or "").strip() or f"新闻{n['id']}"
        enc = tokenizer(text, max_length=max_seq_len, truncation=True, padding="max_length", return_tensors="pt")
        news_id_to_row[int(n["id"])] = i
        input_ids_rows.append(enc["input_ids"][0].tolist())
        attention_rows.append(enc["attention_mask"][0].tolist())

    return (
        news_id_to_row,
        torch.tensor(input_ids_rows, dtype=torch.long),
        torch.tensor(attention_rows, dtype=torch.long),
    )


def build_train_samples(
    behaviors: list[dict],
    news_ids: list[int],
    user_interacted: dict[int, set[int]],
    news_id_to_row: dict[int, int],
    max_history: int,
    neg_samples: int,
    seed: int,
):
    rng = random.Random(seed)
    per_user_seq = defaultdict(list)

    for b in behaviors:
        nid = int(b["news_id"])
        uid = int(b["user_id"])
        if nid in news_id_to_row:
            per_user_seq[uid].append(nid)

    all_news = [nid for nid in news_ids if nid in news_id_to_row]
    samples = []

    for uid, seq in per_user_seq.items():
        if len(seq) < 2:
            continue
        interacted = user_interacted.get(uid, set())
        for i in range(1, len(seq)):
            pos_id = seq[i]
            hist = seq[max(0, i - max_history):i]
            hist_rows = [news_id_to_row[nid] for nid in hist if nid in news_id_to_row]
            if not hist_rows:
                continue

            neg_pool = [nid for nid in all_news if nid not in interacted and nid != pos_id]
            if not neg_pool:
                continue

            k = min(neg_samples, len(neg_pool))
            neg_ids = rng.sample(neg_pool, k)
            cand_rows = [news_id_to_row[pos_id]] + [news_id_to_row[nid] for nid in neg_ids]
            samples.append((hist_rows, cand_rows))

    return samples


def make_batch(
    batch_samples,
    max_history: int,
    news_input_ids: torch.Tensor,
    news_attention: torch.Tensor,
    device: torch.device,
):
    bsz = len(batch_samples)
    cand_len = len(batch_samples[0][1])

    hist_idx = torch.zeros((bsz, max_history), dtype=torch.long)
    hist_valid = torch.zeros((bsz, max_history), dtype=torch.bool)
    cand_idx = torch.zeros((bsz, cand_len), dtype=torch.long)

    for i, (hist_rows, cand_rows) in enumerate(batch_samples):
        h = hist_rows[-max_history:]
        hist_idx[i, :len(h)] = torch.tensor(h, dtype=torch.long)
        hist_valid[i, :len(h)] = True
        cand_idx[i] = torch.tensor(cand_rows, dtype=torch.long)

    hist_ids = news_input_ids[hist_idx].to(device)      # [B,H,L]
    hist_mask = news_attention[hist_idx].to(device)     # [B,H,L]
    cand_ids = news_input_ids[cand_idx].to(device)      # [B,C,L]
    cand_mask = news_attention[cand_idx].to(device)     # [B,C,L]
    hist_valid = hist_valid.to(device)                  # [B,H]
    labels = torch.zeros((bsz,), dtype=torch.long, device=device)  # pos at idx 0

    return hist_ids, hist_mask, cand_ids, cand_mask, hist_valid, labels


def train_model(
    model: BertNrmsModel,
    samples,
    news_input_ids: torch.Tensor,
    news_attention: torch.Tensor,
    max_history: int,
    epochs: int,
    batch_size: int,
    lr: float,
    weight_decay: float,
    device: torch.device,
):
    if not samples:
        return

    model.train()
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=weight_decay)

    for ep in range(1, epochs + 1):
        idx = list(range(len(samples)))
        random.shuffle(idx)
        total_loss = 0.0

        for st in range(0, len(idx), batch_size):
            batch_ids = idx[st: st + batch_size]
            batch_samples = [samples[i] for i in batch_ids]
            hist_ids, hist_mask, cand_ids, cand_mask, hist_valid, labels = make_batch(
                batch_samples, max_history, news_input_ids, news_attention, device
            )

            bsz, hsz, seq_len = hist_ids.shape
            _, csz, _ = cand_ids.shape

            hist_flat_ids = hist_ids.view(bsz * hsz, seq_len)
            hist_flat_mask = hist_mask.view(bsz * hsz, seq_len)
            hist_news_vec = model.encode_news(hist_flat_ids, hist_flat_mask).view(bsz, hsz, -1)
            user_vec = model.encode_user(hist_news_vec, hist_valid)

            cand_flat_ids = cand_ids.view(bsz * csz, seq_len)
            cand_flat_mask = cand_mask.view(bsz * csz, seq_len)
            cand_vec = model.encode_news(cand_flat_ids, cand_flat_mask).view(bsz, csz, -1)

            logits = torch.bmm(cand_vec, user_vec.unsqueeze(-1)).squeeze(-1)  # [B,C]
            loss = F.cross_entropy(logits, labels)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            total_loss += float(loss.item()) * bsz

        print(f"[train] epoch={ep}/{epochs}, samples={len(samples)}, loss={total_loss / len(samples):.6f}")


def infer_news_vecs(model, news_input_ids, news_attention, device, batch_size=128):
    model.eval()
    out = []
    with torch.no_grad():
        for st in range(1, news_input_ids.shape[0], batch_size):
            ed = min(st + batch_size, news_input_ids.shape[0])
            ids = news_input_ids[st:ed].to(device)
            am = news_attention[st:ed].to(device)
            out.append(model.encode_news(ids, am).cpu().numpy())
    return np.concatenate(out, axis=0) if out else np.zeros((0, model.proj.out_features), dtype=np.float32)


def infer_user_vec(model, history_rows, news_input_ids, news_attention, max_history, device):
    if not history_rows:
        return None
    h = list(history_rows)[-max_history:]

    hist_idx = torch.zeros((1, max_history), dtype=torch.long)
    hist_valid = torch.zeros((1, max_history), dtype=torch.bool)
    hist_idx[0, :len(h)] = torch.tensor(h, dtype=torch.long)
    hist_valid[0, :len(h)] = True

    hist_ids = news_input_ids[hist_idx].to(device)      # [1,H,L]
    hist_mask = news_attention[hist_idx].to(device)     # [1,H,L]
    hist_valid = hist_valid.to(device)                  # [1,H]

    with torch.no_grad():
        _, hsz, seq_len = hist_ids.shape
        hist_flat_ids = hist_ids.view(hsz, seq_len)
        hist_flat_mask = hist_mask.view(hsz, seq_len)
        hist_news_vec = model.encode_news(hist_flat_ids, hist_flat_mask).view(1, hsz, -1)
        user_vec = model.encode_user(hist_news_vec, hist_valid)
        return user_vec.squeeze(0).cpu().numpy().astype(np.float32)


def save_news_embedding(cursor, news_id_to_vec, model_name: str, updated_at: datetime):
    rows = []
    for news_id, vec in news_id_to_vec.items():
        rows.append(
            (
                news_id,
                json.dumps([round(float(v), 6) for v in vec], ensure_ascii=False),
                int(vec.shape[0]),
                model_name,
                updated_at,
            )
        )

    if rows:
        cursor.executemany(
            """
            insert into news_embedding(news_id, vec, dim, model_name, updated_at)
            values(%s, %s, %s, %s, %s)
            on duplicate key update
              vec = values(vec),
              dim = values(dim),
              model_name = values(model_name),
              updated_at = values(updated_at)
            """,
            rows,
        )


def save_user_profile(cursor, user_id_to_vec, behavior_count, updated_at: datetime):
    rows = []
    for user_id, vec in user_id_to_vec.items():
        rows.append(
            (
                user_id,
                json.dumps([round(float(v), 6) for v in vec], ensure_ascii=False),
                int(vec.shape[0]),
                int(behavior_count.get(user_id, 0)),
                updated_at,
            )
        )

    if rows:
        cursor.executemany(
            """
            insert into user_profile(user_id, vec, dim, behavior_count, updated_at)
            values(%s, %s, %s, %s, %s)
            on duplicate key update
              vec = values(vec),
              dim = values(dim),
              behavior_count = values(behavior_count),
              updated_at = values(updated_at)
            """,
            rows,
        )


def save_user_recommend(cursor, rows):
    if rows:
        cursor.executemany(
            """
            insert into user_recommend(user_id, news_id, score, rank_no, reason, updated_at)
            values(%s, %s, %s, %s, %s, %s)
            on duplicate key update
              score = values(score),
              rank_no = values(rank_no),
              reason = values(reason),
              updated_at = values(updated_at)
            """,
            rows,
        )


def main():
    args = parse_args()
    set_seed(args.seed)
    device = torch.device(args.device)

    print("[1/6] load db data")
    conn = pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
        charset=args.charset,
        cursorclass=DictCursor,
        autocommit=False,
    )

    try:
        with conn.cursor() as cursor:
            news_list = load_news(cursor)
            users = load_users(cursor)
            behaviors = load_behaviors(cursor)

        if not news_list:
            print("no active news found, skip")
            return

        print("[2/6] tokenize news and build train samples")
        tokenizer = AutoTokenizer.from_pretrained(args.model_name)
        news_id_to_row, news_input_ids, news_attention = tokenize_news(tokenizer, news_list, args.max_seq_len)

        user_interacted = defaultdict(set)
        per_user_history_rows = defaultdict(list)
        behavior_count = defaultdict(int)

        for b in behaviors:
            uid = int(b["user_id"])
            nid = int(b["news_id"])
            if nid not in news_id_to_row:
                continue
            row = news_id_to_row[nid]
            user_interacted[uid].add(nid)
            per_user_history_rows[uid].append(row)
            behavior_count[uid] += 1

        news_ids = [int(n["id"]) for n in news_list]
        train_samples = build_train_samples(
            behaviors=behaviors,
            news_ids=news_ids,
            user_interacted=user_interacted,
            news_id_to_row=news_id_to_row,
            max_history=args.max_history,
            neg_samples=args.neg_samples,
            seed=args.seed,
        )

        print(f"[3/6] train NRMS: model={args.model_name}, samples={len(train_samples)}")
        model = BertNrmsModel(
            model_name=args.model_name,
            embed_dim=args.embed_dim,
            num_heads=args.num_heads,
            train_bert=args.train_bert,
        ).to(device)

        if train_samples:
            train_model(
                model=model,
                samples=train_samples,
                news_input_ids=news_input_ids,
                news_attention=news_attention,
                max_history=args.max_history,
                epochs=args.epochs,
                batch_size=args.batch_size,
                lr=args.lr,
                weight_decay=args.weight_decay,
                device=device,
            )
        else:
            print("[train] no valid train samples, skip training and use initialized encoder only")

        print("[4/6] infer news/user vectors")
        news_vecs = infer_news_vecs(model, news_input_ids, news_attention, device=device, batch_size=args.batch_size)
        row_to_news_id = {row: nid for nid, row in news_id_to_row.items()}

        news_id_to_vec = {}
        for row in range(1, news_input_ids.shape[0]):
            nid = row_to_news_id[row]
            news_id_to_vec[nid] = news_vecs[row - 1]

        user_id_to_vec = {}
        for uid in users:
            vec = infer_user_vec(
                model=model,
                history_rows=per_user_history_rows.get(uid, []),
                news_input_ids=news_input_ids,
                news_attention=news_attention,
                max_history=args.max_history,
                device=device,
            )
            if vec is not None:
                user_id_to_vec[uid] = vec

        print("[5/6] build topN recommend list")
        now_dt = datetime.now()
        view_counts = [int(n["view_count"] or 0) for n in news_list]
        min_view, max_view = min(view_counts), max(view_counts)
        news_map = {int(n["id"]): n for n in news_list}

        category_pref = defaultdict(lambda: defaultdict(float))
        for b in behaviors:
            uid = int(b["user_id"])
            nid = int(b["news_id"])
            news = news_map.get(nid)
            if news is None:
                continue
            w = behavior_weight(
                str(b["action_type"]),
                b["action_time"],
                now_dt,
                args.browse_weight,
                args.collect_weight,
                args.time_decay_lambda,
            )
            category_pref[uid][int(news["category_id"] or 0)] += w

        rec_rows = []
        updated_at = utc_now()

        for uid in users:
            interacted = user_interacted.get(uid, set())
            candidates = [n for n in news_list if int(n["id"]) not in interacted]
            if not candidates:
                continue

            pref = category_pref.get(uid, {})
            pref_sum = sum(pref.values())
            pref_ratio = {cid: val / pref_sum for cid, val in pref.items()} if pref_sum > 0 else {}

            user_vec = user_id_to_vec.get(uid)
            ranked = []

            for n in candidates:
                nid = int(n["id"])
                hot_score = normalize_score(float(n["view_count"] or 0), min_view, max_view)
                cat_bonus = pref_ratio.get(int(n["category_id"] or 0), 0.0)

                if user_vec is not None and nid in news_id_to_vec:
                    sim = float(np.dot(user_vec, news_id_to_vec[nid]))
                    score = 0.80 * sim + 0.15 * hot_score + 0.05 * cat_bonus
                    reason = "personalized_nrms"
                else:
                    score = 0.90 * hot_score + 0.10 * cat_bonus
                    reason = "cold_start"

                ranked.append((nid, score, reason))

            ranked.sort(key=lambda x: x[1], reverse=True)
            for rk, (nid, score, reason) in enumerate(ranked[:args.top_n], start=1):
                rec_rows.append((uid, nid, float(score), rk, reason, updated_at))

        print("[6/6] write vectors and recommend rows to db")
        with conn.cursor() as cursor:
            save_news_embedding(cursor, news_id_to_vec, f"{args.model_name}+NRMS", updated_at)
            save_user_profile(cursor, user_id_to_vec, behavior_count, updated_at)
            cursor.execute("delete from user_recommend")
            save_user_recommend(cursor, rec_rows)

        conn.commit()
        print(f"done: users={len(users)}, user_profile={len(user_id_to_vec)}, user_recommend={len(rec_rows)}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
