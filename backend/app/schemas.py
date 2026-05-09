from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CandidateCreate(BaseModel):
    name: str
    email: EmailStr
    role_applied: str
    status: str = "new"
    skills: list[str] = []
    internal_notes: str | None = None


class CandidateSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: EmailStr
    role_applied: str
    status: str
    skills: list[str]
    created_at: datetime


class CandidateListResponse(BaseModel):
    items: list[CandidateSummary]
    total: int
    offset: int
    limit: int


class ScoreCreateRequest(BaseModel):
    category: str = Field(min_length=1, max_length=255)
    score: int = Field(ge=1, le=5)
    note: str | None = None


class ScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    candidate_id: str
    category: str
    score: int
    reviewer_id: str
    note: str | None = None
    created_at: datetime


class CandidateDetail(BaseModel):
    id: str
    name: str
    email: EmailStr
    role_applied: str
    status: str
    skills: list[str]
    ai_summary: str
    created_at: datetime
    scores: list[ScoreOut]
    internal_notes: str | None = None
