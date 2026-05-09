import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user, require_admin
from app.database import get_db
from app.models import Candidate, User
from app.repository import (
    create_candidate as repo_create_candidate,
    create_score as repo_create_score,
    get_candidate,
    get_candidate_by_email,
    list_all_candidates,
    list_scores_for_candidate,
    soft_delete_candidate,
    update_candidate_fields,
)
from app.schemas import (
    CandidateCreate,
    CandidateDetail,
    CandidateListResponse,
    CandidateSummary,
    ScoreCreateRequest,
    ScoreOut,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


def _summary_from(candidate: Candidate) -> CandidateSummary:
    return CandidateSummary(
        id=candidate.id,
        name=candidate.name,
        email=candidate.email,
        role_applied=candidate.role_applied,
        status=candidate.status,
        skills=list(candidate.skills),
        created_at=candidate.created_at,
    )


def _matches_filters(
    candidate: Candidate,
    *,
    status_filter: str | None,
    role_applied: str | None,
    skill: str | None,
    keyword: str | None,
) -> bool:
    if status_filter and candidate.status != status_filter:
        return False
    if role_applied and candidate.role_applied != role_applied:
        return False
    if skill:
        skill_lower = skill.lower()
        if not any(skill_lower in (s or "").lower() for s in candidate.skills):
            return False
    if keyword:
        kw = keyword.lower()
        haystack = f"{candidate.name} {candidate.email} {candidate.role_applied}".lower()
        if kw not in haystack:
            return False
    return True


@router.post("", response_model=CandidateSummary, status_code=status.HTTP_201_CREATED)
def create_candidate(
    payload: CandidateCreate,
    table=Depends(get_db),
    _: User = Depends(require_admin),
):
    if get_candidate_by_email(table, payload.email):
        raise HTTPException(status_code=400, detail="Candidate email already exists")

    candidate = repo_create_candidate(
        table,
        name=payload.name,
        email=payload.email,
        role_applied=payload.role_applied,
        status=payload.status,
        skills=payload.skills,
        internal_notes=payload.internal_notes,
    )
    return _summary_from(candidate)


@router.get("", response_model=CandidateListResponse)
def list_candidates(
    status_filter: str | None = Query(default=None, alias="status"),
    role_applied: str | None = None,
    skill: str | None = None,
    keyword: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    table=Depends(get_db),
    _: User = Depends(get_current_user),
):
    candidates = list_all_candidates(table)
    filtered = [
        c for c in candidates
        if _matches_filters(
            c,
            status_filter=status_filter,
            role_applied=role_applied,
            skill=skill,
            keyword=keyword,
        )
    ]
    total = len(filtered)
    page = filtered[offset : offset + limit]
    return CandidateListResponse(
        items=[_summary_from(c) for c in page],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{candidate_id}", response_model=CandidateDetail)
def get_candidate_detail(
    candidate_id: str,
    table=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    candidate = get_candidate(table, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    reviewer_filter = None if current_user.role == "admin" else current_user.id
    scores = list_scores_for_candidate(table, candidate_id, reviewer_id=reviewer_filter)
    score_items = [
        ScoreOut(
            id=s.id,
            candidate_id=s.candidate_id,
            category=s.category,
            score=s.score,
            reviewer_id=s.reviewer_id,
            note=s.note,
            created_at=s.created_at,
        )
        for s in scores
    ]

    internal_notes = candidate.internal_notes if current_user.role == "admin" else None
    return CandidateDetail(
        id=candidate.id,
        name=candidate.name,
        email=candidate.email,
        role_applied=candidate.role_applied,
        status=candidate.status,
        skills=list(candidate.skills),
        ai_summary=candidate.ai_summary,
        created_at=candidate.created_at,
        scores=score_items,
        internal_notes=internal_notes,
    )


@router.post("/{candidate_id}/scores", response_model=ScoreOut, status_code=status.HTTP_201_CREATED)
def create_score(
    candidate_id: str,
    payload: ScoreCreateRequest,
    table=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    candidate = get_candidate(table, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    score = repo_create_score(
        table,
        candidate_id=candidate_id,
        category=payload.category,
        score_value=payload.score,
        reviewer_id=current_user.id,
        note=payload.note,
    )
    return ScoreOut(
        id=score.id,
        candidate_id=score.candidate_id,
        category=score.category,
        score=score.score,
        reviewer_id=score.reviewer_id,
        note=score.note,
        created_at=score.created_at,
    )


@router.post("/{candidate_id}/summary")
async def generate_summary(
    candidate_id: str,
    table=Depends(get_db),
    _: User = Depends(get_current_user),
):
    candidate = get_candidate(table, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    await asyncio.sleep(2)
    scores = list_scores_for_candidate(table, candidate_id)
    if scores:
        avg_score = round(sum(s.score for s in scores) / len(scores), 2)
        summary = (
            f"{candidate.name} applied for {candidate.role_applied}. "
            f"Average review score is {avg_score} across {len(scores)} submissions."
        )
    else:
        summary = f"{candidate.name} has no submitted scores yet for {candidate.role_applied}."
    update_candidate_fields(table, candidate_id, {"ai_summary": summary})
    return {"candidate_id": candidate_id, "summary": summary, "generated_at": datetime.utcnow().isoformat()}


@router.patch("/{candidate_id}/internal-notes")
def update_internal_notes(
    candidate_id: str,
    payload: dict,
    table=Depends(get_db),
    _: User = Depends(require_admin),
):
    candidate = get_candidate(table, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    notes = str(payload.get("internal_notes", ""))
    update_candidate_fields(table, candidate_id, {"internal_notes": notes})
    return {"candidate_id": candidate_id, "internal_notes": notes}


@router.delete("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate(
    candidate_id: str,
    table=Depends(get_db),
    _: User = Depends(require_admin),
):
    candidate = get_candidate(table, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    soft_delete_candidate(table, candidate_id)
