import uuid

from fastapi import FastAPI, HTTPException

from app.config import settings
from app.model_loader import load_artifacts
from app.ranker import Ranker
from app.schemas import HealthResponse, RankRequest, RankResponse

app = FastAPI(title=settings.app_name)


@app.on_event("startup")
def startup_event() -> None:
    artifacts = load_artifacts()
    app.state.model_loaded = artifacts.model_loaded
    app.state.model_detail = artifacts.detail
    app.state.model_version = settings.model_version
    app.state.ranker = None

    if artifacts.model_loaded and artifacts.model is not None and artifacts.tokenizer is not None:
        app.state.ranker = Ranker(artifacts.model, artifacts.tokenizer, artifacts.news_index)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok" if app.state.model_loaded else "degraded",
        modelLoaded=bool(app.state.model_loaded),
        modelVersion=app.state.model_version,
        detail=app.state.model_detail,
    )


@app.post("/rank", response_model=RankResponse)
def rank(request: RankRequest) -> RankResponse:
    request_id = request.requestId or str(uuid.uuid4())

    if app.state.ranker is None:
        raise HTTPException(status_code=503, detail=f"model unavailable: {app.state.model_detail}")

    try:
        items = app.state.ranker.rank(
            history_news_ids=request.history_news_ids,
            candidate_news=request.candidate_news,
            top_k=request.top_k,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"inference failed: {exc}") from exc

    return RankResponse(requestId=request_id, items=items, modelVersion=app.state.model_version)
