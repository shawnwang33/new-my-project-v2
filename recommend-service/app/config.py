import os
from dataclasses import dataclass


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "nrms-bert-ranker")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8001"))

    model_path: str = os.getenv(
        "MODEL_PATH",
        r"d:\Downloads\news-system\recommend-service\models\nrms_bert_model.pth",
    )
    model_version: str = os.getenv("MODEL_VERSION", "nrms_bert_model.pth")
    tokenizer_dir: str = os.getenv(
        "TOKENIZER_DIR",
        r"d:\Downloads\news-system\recommend-service\tokenizer",
    )
    bert_model_name: str = os.getenv("BERT_MODEL_NAME", "distilbert-base-uncased")

    # This JSON file should include all news text for id -> text lookup.
    # Format: [{"id":1001,"title":"...","summary":"...","content":"..."}]
    news_index_path: str = os.getenv(
        "NEWS_INDEX_PATH",
        r"d:\Downloads\news-system\recommend-service\models\news_index.json",
    )

    device: str = os.getenv("DEVICE", "cpu")
    max_history_len: int = int(os.getenv("MAX_HISTORY_LEN", "50"))
    max_news_len: int = int(os.getenv("MAX_NEWS_LEN", "30"))
    max_topk: int = int(os.getenv("MAX_TOPK", "200"))
    infer_batch_size: int = int(os.getenv("INFER_BATCH_SIZE", "64"))


settings = Settings()
