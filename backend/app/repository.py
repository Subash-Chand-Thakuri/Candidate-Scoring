"""DynamoDB query/mutation helpers.

Routers should depend on these instead of touching boto3 directly. The `table`
argument is the high-level boto3 Table resource (yielded from `get_db`).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from boto3.dynamodb.conditions import Attr, Key

from app.database import EMAIL_INDEX, TYPE_INDEX
from app.models import (
    CANDIDATE_TYPE,
    Candidate,
    Score,
    User,
    candidate_email_lookup,
    candidate_pk,
    user_email_lookup,
    user_pk,
)


def _new_id() -> str:
    return str(uuid.uuid4())


# ---------- Users ----------


def get_user_by_email(table, email: str) -> User | None:
    response = table.query(
        IndexName=EMAIL_INDEX,
        KeyConditionExpression=Key("email_lookup").eq(user_email_lookup(email)),
        Limit=1,
    )
    items = response.get("Items") or []
    if not items:
        return None
    return User.from_item(items[0])


def get_user_by_id(table, user_id: str) -> User | None:
    response = table.get_item(Key={"PK": user_pk(user_id), "SK": "META"})
    item = response.get("Item")
    return User.from_item(item) if item else None


def create_user(table, *, email: str, password_hash: str, role: str) -> User:
    user = User(
        id=_new_id(),
        email=email,
        password_hash=password_hash,
        role=role,
        created_at=datetime.utcnow(),
    )
    table.put_item(
        Item=user.to_item(),
        ConditionExpression="attribute_not_exists(PK)",
    )
    return user


# ---------- Candidates ----------


def get_candidate_by_email(table, email: str) -> Candidate | None:
    response = table.query(
        IndexName=EMAIL_INDEX,
        KeyConditionExpression=Key("email_lookup").eq(candidate_email_lookup(email)),
        Limit=1,
    )
    items = response.get("Items") or []
    if not items:
        return None
    return Candidate.from_item(items[0])


def get_candidate(table, candidate_id: str) -> Candidate | None:
    response = table.get_item(Key={"PK": candidate_pk(candidate_id), "SK": "META"})
    item = response.get("Item")
    if not item:
        return None
    candidate = Candidate.from_item(item)
    if candidate.deleted_at is not None:
        return None
    return candidate


def create_candidate(
    table,
    *,
    name: str,
    email: str,
    role_applied: str,
    status: str,
    skills: list[str],
    internal_notes: str | None,
) -> Candidate:
    candidate = Candidate(
        id=_new_id(),
        name=name,
        email=email,
        role_applied=role_applied,
        status=status,
        skills=skills or [],
        internal_notes=internal_notes or "",
        ai_summary="",
        created_at=datetime.utcnow(),
        deleted_at=None,
    )
    table.put_item(
        Item=candidate.to_item(),
        ConditionExpression="attribute_not_exists(PK)",
    )
    return candidate


def list_all_candidates(table) -> list[Candidate]:
    """Query the TypeIndex for every non-deleted candidate ordered desc by created_at.

    For this app's scale, paginating in-app over the full result is acceptable.
    Replace with cursor-based pagination if the candidate count grows.
    """
    items: list[dict[str, Any]] = []
    response = table.query(
        IndexName=TYPE_INDEX,
        KeyConditionExpression=Key("entity_type").eq(CANDIDATE_TYPE),
        ScanIndexForward=False,
    )
    items.extend(response.get("Items") or [])
    while "LastEvaluatedKey" in response:
        response = table.query(
            IndexName=TYPE_INDEX,
            KeyConditionExpression=Key("entity_type").eq(CANDIDATE_TYPE),
            ScanIndexForward=False,
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        items.extend(response.get("Items") or [])

    candidates = [Candidate.from_item(item) for item in items]
    return [c for c in candidates if c.deleted_at is None]


def update_candidate_fields(table, candidate_id: str, fields: dict[str, Any]) -> None:
    if not fields:
        return
    expr_names = {f"#{k}": k for k in fields}
    expr_values = {f":{k}": v for k, v in fields.items()}
    update_expr = "SET " + ", ".join(f"#{k} = :{k}" for k in fields)
    table.update_item(
        Key={"PK": candidate_pk(candidate_id), "SK": "META"},
        UpdateExpression=update_expr,
        ExpressionAttributeNames=expr_names,
        ExpressionAttributeValues=expr_values,
        ConditionExpression=Attr("PK").exists(),
    )


def soft_delete_candidate(table, candidate_id: str) -> None:
    update_candidate_fields(
        table,
        candidate_id,
        {
            "deleted_at": datetime.utcnow().isoformat(),
            "status": "archived",
        },
    )


# ---------- Scores ----------


def list_scores_for_candidate(
    table, candidate_id: str, *, reviewer_id: str | None = None
) -> list[Score]:
    response = table.query(
        KeyConditionExpression=Key("PK").eq(candidate_pk(candidate_id))
        & Key("SK").begins_with("SCORE#"),
        ScanIndexForward=False,
    )
    scores = [Score.from_item(item) for item in (response.get("Items") or [])]
    if reviewer_id is not None:
        scores = [s for s in scores if s.reviewer_id == reviewer_id]
    return scores


def create_score(
    table,
    *,
    candidate_id: str,
    category: str,
    score_value: int,
    reviewer_id: str,
    note: str | None,
) -> Score:
    score = Score(
        id=_new_id(),
        candidate_id=candidate_id,
        category=category,
        score=score_value,
        reviewer_id=reviewer_id,
        note=note,
        created_at=datetime.utcnow(),
    )
    table.put_item(Item=score.to_item())
    return score
