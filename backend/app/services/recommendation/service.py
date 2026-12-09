import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, undefer

from app.database.compat import destination_metadata_available
from app.database.models import Destination, RecommendationResult, RecommendationRun, SavedPlace, Trip, TripMember, User, UserPreferences
from app.schemas.destination import DestinationOut
from app.schemas.misc import ExcludedItem, RecommendationItem, RecommendationRequest, RecommendationRunOut, RecommendationRunSummary
from app.services.access import effective_status
from app.services.recommendation import engine
from app.services.recommendation.engine import ALGORITHM_VERSION, Facts, History, Prefs, explain


def _facts(d: Destination, meta: bool) -> Facts:
    return Facts(id=str(d.id), name=d.name, category=d.category, country=d.country, text=f"{d.name} {d.description or ''}".lower(),
                 budget=d.estimated_budget, popularity=float(d.popularity_score), rating=float(d.average_rating) if d.average_rating is not None else None,
                 min_days=d.recommended_min_days if meta else None, max_days=d.recommended_max_days if meta else None,
                 best_months=list(d.best_months) if meta and d.best_months else None, tags=list(d.tags) if meta and d.tags else None)


def _history(db: Session, user: User) -> History:
    h = History()
    h.saved_categories = {c.lower() for c in db.scalars(select(Destination.category).join(SavedPlace, SavedPlace.destination_id == Destination.id).where(SavedPlace.user_id == user.id))}
    rows = db.execute(select(Trip, Destination.category).join(TripMember, TripMember.trip_id == Trip.id).outerjoin(Destination, Destination.id == Trip.destination_id)
                      .where(TripMember.user_id == user.id, TripMember.invitation_status == "accepted")).all()
    for trip, cat in rows:
        status = effective_status(trip)
        if trip.destination_id and status == "completed":
            h.visited_ids.add(str(trip.destination_id))
            if cat:
                h.past_categories.add(cat.lower())
        elif trip.destination_id and status in ("upcoming", "ongoing"):
            h.planned_ids.add(str(trip.destination_id))
    return h


def _prefs(db: Session, user: User, req: RecommendationRequest) -> tuple[Prefs, str]:
    saved = db.get(UserPreferences, user.id)
    explicit = any(v is not None for v in (req.categories, req.travel_styles, req.budget, req.start_date, req.activities))
    p = Prefs(categories=req.categories if req.categories is not None else list(saved.preferred_categories if saved else []),
              styles=req.travel_styles if req.travel_styles is not None else list(saved.preferred_travel_styles if saved else []),
              activities=req.activities or [],
              budget_total=req.budget if req.budget is not None else (float(saved.default_budget) if saved and saved.default_budget is not None else None),
              travellers=req.travellers, start=req.start_date, end=req.end_date or req.start_date, country=req.country,
              min_rating=req.min_rating, strict_budget=req.strict_budget)
    return p, "request" if explicit else "profile"


def _item(d: Destination, score: float, explanation: str, reasons=None, warnings=None, breakdown=None) -> RecommendationItem:
    return RecommendationItem(destination=DestinationOut.model_validate(d), score=Decimal(str(score)), explanation=explanation,
                              reasons=reasons or [], warnings=warnings or [], breakdown=breakdown or {})


def run_out(run: RecommendationRun, **extra) -> RecommendationRunOut:
    return RecommendationRunOut(run_id=run.id, created_at=run.created_at, algorithm_version=run.algorithm_version, input_preferences=run.input_preferences,
                                budget_limit=run.budget_limit, results=[_item(r.destination, r.score, r.explanation or "") for r in run.results], **extra)


def create_run(db: Session, user: User, req: RecommendationRequest) -> RecommendationRunOut:
    meta = destination_metadata_available()
    stmt = select(Destination).where(Destination.is_active.is_(True))
    if meta:
        stmt = stmt.options(undefer(Destination.recommended_min_days), undefer(Destination.recommended_max_days), undefer(Destination.best_months), undefer(Destination.tags))
    dests = {str(d.id): d for d in db.scalars(stmt)}
    prefs, source = _prefs(db, user, req)
    ranked = engine.rank([_facts(d, meta) for d in dests.values()], prefs, _history(db, user))
    kept = [(f, s) for f, s in ranked if s.excluded is None][: req.limit]
    excluded = [ExcludedItem(name=f.name, reason=s.excluded) for f, s in ranked if s.excluded]

    run = RecommendationRun(user_id=user.id, algorithm_version=ALGORITHM_VERSION,
                            budget_limit=Decimal(str(prefs.budget_total)) if prefs.budget_total is not None else None,
                            input_preferences={"source": source, "categories": prefs.categories, "travel_styles": prefs.styles, "activities": prefs.activities,
                                               "travellers": prefs.travellers, "start_date": prefs.start.isoformat() if prefs.start else None,
                                               "end_date": prefs.end.isoformat() if prefs.end else None, "country": prefs.country, "min_rating": prefs.min_rating,
                                               "strict_budget": prefs.strict_budget, "metadata_used": meta})
    db.add(run)
    db.flush()
    for i, (f, s) in enumerate(kept):
        run.results.append(RecommendationResult(destination_id=uuid.UUID(f.id), score=Decimal(str(s.score)), explanation=explain(s.reasons, s.warnings), display_order=i))
    db.commit()
    items = [_item(dests[f.id], s.score, explain(s.reasons, s.warnings), s.reasons, s.warnings, s.breakdown) for f, s in kept]
    message = None if items else "No destination matches all of your constraints. Try a higher budget, fewer filters or different dates."
    return RecommendationRunOut(run_id=run.id, created_at=run.created_at, algorithm_version=run.algorithm_version, input_preferences=run.input_preferences,
                                budget_limit=run.budget_limit, results=items, excluded=excluded[:10], excluded_count=len(excluded), message=message)


def _load_run(db: Session, run_id: uuid.UUID, user: User | None = None) -> RecommendationRun | None:
    stmt = select(RecommendationRun).where(RecommendationRun.id == run_id).options(selectinload(RecommendationRun.results).selectinload(RecommendationResult.destination))
    if user is not None:
        stmt = stmt.where(RecommendationRun.user_id == user.id)
    return db.scalar(stmt)


def latest_run(db: Session, user: User) -> RecommendationRunOut | None:
    rid = db.scalar(select(RecommendationRun.id).where(RecommendationRun.user_id == user.id).order_by(RecommendationRun.created_at.desc()).limit(1))
    return run_out(_load_run(db, rid)) if rid else None


def get_run(db: Session, user: User, run_id: uuid.UUID) -> RecommendationRunOut | None:
    run = _load_run(db, run_id, user)  # filtered by owner: someone else's run id gives None (404)
    return run_out(run) if run else None


def history(db: Session, user: User, limit: int) -> list[RecommendationRunSummary]:
    runs = db.scalars(select(RecommendationRun).where(RecommendationRun.user_id == user.id)
                      .options(selectinload(RecommendationRun.results)).order_by(RecommendationRun.created_at.desc()).limit(limit))
    return [RecommendationRunSummary(run_id=r.id, created_at=r.created_at, algorithm_version=r.algorithm_version,
                                     result_count=len(r.results), budget_limit=r.budget_limit) for r in runs]
