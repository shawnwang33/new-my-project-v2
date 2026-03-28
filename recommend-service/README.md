# recommend-service (FastAPI)

NRMS+BERT inference service for `/rank`.

## 1. Install

```bash
cd d:\Downloads\news-system\recommend-service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Files You Must Prepare

- `models/nrms_bert_model.pth` (already present)
- `tokenizer/` files (recommended)  
  e.g. `vocab.txt`, `tokenizer_config.json`, `special_tokens_map.json`
- `models/news_index.json`  
  format:

```json
[
  {
    "id": 1001,
    "title": "xxx",
    "summary": "xxx",
    "content": "xxx"
  }
]
```

`history_news_ids` in request are resolved via this file.

## 3. Important About state_dict

Your `.pth` is `state_dict`, so model architecture must match training exactly.

Current `app/model_def.py` contains a minimal NRMS+BERT structure and supports:
- loading `state_dict`
- warning if key mismatch

If `/health` detail shows mismatch, replace `app/model_def.py` with your exact Kaggle training model class and keep function:

```python
def build_model_and_load_state_dict(state_dict, bert_model_name, device):
    ...
    return model, warning_message
```

## 4. Run

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

## 5. API

### `GET /health`

Response:

```json
{
  "status": "ok",
  "modelLoaded": true,
  "modelVersion": "nrms_bert_model.pth",
  "detail": "ok"
}
```

### `POST /rank`

Request:

```json
{
  "requestId": "demo-1",
  "userId": 1,
  "historyNewsIds": [1001, 1002],
  "candidateNews": [
    { "id": 1010, "title": "title", "summary": "summary", "content": "content" },
    { "id": 1011, "title": "title2", "summary": "summary2", "content": "content2" }
  ],
  "topK": 10
}
```

Response:

```json
{
  "requestId": "demo-1",
  "items": [
    { "newsId": 1011, "score": 0.88 },
    { "newsId": 1010, "score": 0.75 }
  ],
  "modelVersion": "nrms_bert_model.pth"
}
```

## 6. Export `news_index.json` From MySQL (example)

You can export all online news from `web.news_article`:

```sql
SELECT id, title, summary, content
FROM news_article
WHERE status = 1;
```

Then convert result rows to JSON array and save to `models/news_index.json`.

