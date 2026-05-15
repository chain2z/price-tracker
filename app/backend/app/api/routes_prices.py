from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.database import get_session
from app.schemas import PriceSnapshotOut
from app.services.price_service import get_price_history


router = APIRouter(prefix="/api", tags=["prices"])


@router.get("/watchlist/{watched_id}/price-history", response_model=list[PriceSnapshotOut])
def price_history(watched_id: int, session: Session = Depends(get_session)) -> list[PriceSnapshotOut]:
    return get_price_history(session, watched_id)
