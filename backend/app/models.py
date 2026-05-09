"""Domain models and DynamoDB item marshaling helpers.

Single-table layout:
    User      PK=USER#<id>          SK=META
    Candidate PK=CANDIDATE#<id>     SK=META
    Score     PK=CANDIDATE#<id>     SK=SCORE#<created_at>#<id>

GSIs:
    EmailIndex  email_lookup  -> "USER#<email>" or "CANDIDATE#<email>"
    TypeIndex   entity_type, created_at  -> list candidates by created_at
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


USER_TYPE = "USER"
CANDIDATE_TYPE = "CANDIDATE"
SCORE_TYPE = "SCORE"


def user_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def candidate_pk(candidate_id: str) -> str:
    return f"CANDIDATE#{candidate_id}"


def score_sk(created_at: datetime, score_id: str) -> str:
    return f"SCORE#{created_at.isoformat()}#{score_id}"


def user_email_lookup(email: str) -> str:
    return f"USER#{email.lower()}"


def candidate_email_lookup(email: str) -> str:
    return f"CANDIDATE#{email.lower()}"


def _coerce_int(value: Any) -> int:
    if isinstance(value, Decimal):
        return int(value)
    return int(value)


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def _parse_optional_dt(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    return _parse_dt(value)


@dataclass
class User:
    id: str
    email: str
    password_hash: str
    role: str
    created_at: datetime

    def to_item(self) -> dict[str, Any]:
        return {
            "PK": user_pk(self.id),
            "SK": "META",
            "entity_type": USER_TYPE,
            "email_lookup": user_email_lookup(self.email),
            "id": self.id,
            "email": self.email,
            "password_hash": self.password_hash,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "User":
        return cls(
            id=item["id"],
            email=item["email"],
            password_hash=item["password_hash"],
            role=item["role"],
            created_at=_parse_dt(item["created_at"]),
        )


@dataclass
class Candidate:
    id: str
    name: str
    email: str
    role_applied: str
    status: str
    skills: list[str] = field(default_factory=list)
    internal_notes: str = ""
    ai_summary: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    deleted_at: datetime | None = None

    def to_item(self) -> dict[str, Any]:
        return {
            "PK": candidate_pk(self.id),
            "SK": "META",
            "entity_type": CANDIDATE_TYPE,
            "email_lookup": candidate_email_lookup(self.email),
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role_applied": self.role_applied,
            "status": self.status,
            "skills": list(self.skills),
            "internal_notes": self.internal_notes or "",
            "ai_summary": self.ai_summary or "",
            "created_at": self.created_at.isoformat(),
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else "",
        }

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "Candidate":
        return cls(
            id=item["id"],
            name=item["name"],
            email=item["email"],
            role_applied=item["role_applied"],
            status=item["status"],
            skills=list(item.get("skills") or []),
            internal_notes=item.get("internal_notes", "") or "",
            ai_summary=item.get("ai_summary", "") or "",
            created_at=_parse_dt(item["created_at"]),
            deleted_at=_parse_optional_dt(item.get("deleted_at")),
        )


@dataclass
class Score:
    id: str
    candidate_id: str
    category: str
    score: int
    reviewer_id: str
    note: str | None
    created_at: datetime

    def to_item(self) -> dict[str, Any]:
        return {
            "PK": candidate_pk(self.candidate_id),
            "SK": score_sk(self.created_at, self.id),
            "entity_type": SCORE_TYPE,
            "id": self.id,
            "candidate_id": self.candidate_id,
            "category": self.category,
            "score": self.score,
            "reviewer_id": self.reviewer_id,
            "note": self.note,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "Score":
        return cls(
            id=item["id"],
            candidate_id=item["candidate_id"],
            category=item["category"],
            score=_coerce_int(item["score"]),
            reviewer_id=item["reviewer_id"],
            note=item.get("note"),
            created_at=_parse_dt(item["created_at"]),
        )
