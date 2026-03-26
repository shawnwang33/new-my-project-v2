from typing import List, Optional

from pydantic import BaseModel, Field


class CandidateNews(BaseModel):
    id: int
    title: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None


class RankRequest(BaseModel):
    requestId: Optional[str] = None
    user_id: int = Field(..., alias="userId")
    history_news_ids: List[int] = Field(default_factory=list, alias="historyNewsIds")
    candidate_news: List[CandidateNews] = Field(default_factory=list, alias="candidateNews")
    top_k: int = Field(20, alias="topK")

    model_config = {"populate_by_name": True}


class RankItem(BaseModel):
    newsId: int
    score: float


class RankResponse(BaseModel):
    requestId: Optional[str] = None
    items: List[RankItem]
    modelVersion: str


class HealthResponse(BaseModel):
    status: str
    modelLoaded: bool
    modelVersion: str
    detail: Optional[str] = None
