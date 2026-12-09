import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFound
from app.database.connection import get_db
from app.database.models import User
from app.schemas.misc import RecommendationRequest, RecommendationRunOut, RecommendationRunSummary
from app.services.recommendation import service as svc

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", response_model=RecommendationRunOut, status_code=201)
def run(data: RecommendationRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.create_run(db, user, data)


@router.get("", response_model=RecommendationRunOut)
def latest(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Latest stored run; if you have none yet, one is generated from your saved preferences."""
    return svc.latest_run(db, user) or svc.create_run(db, user, RecommendationRequest())


@router.get("/runs/{run_id}", response_model=RecommendationRunOut)
def get_run(run_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A previous run and its stored results (only your own)."""
    run = svc.get_run(db, user, run_id)
    if run is None:
        raise NotFound("Recommendation run not found.")
    return run


@router.get("/history", response_model=list[RecommendationRunSummary])
def history(limit: int = Query(20, ge=1, le=100), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.history(db, user, limit)
