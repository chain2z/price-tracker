from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.schemas import AddWatchlistRequest, RefreshResponse, UpdateWatchlistRequest, WatchlistItemOut
from app.services.watchlist_service import (
    add_to_watchlist,
    delete_watchlist_item,
    list_watchlist,
    refresh_watchlist,
    update_watchlist_item,
    watchlist_out,
)


router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[WatchlistItemOut])
def get_watchlist(session: Session = Depends(get_session)) -> list[WatchlistItemOut]:
    return list_watchlist(session)


@router.post("", response_model=WatchlistItemOut)
def add_item(request: AddWatchlistRequest, session: Session = Depends(get_session)) -> WatchlistItemOut:
    try:
        item = add_to_watchlist(session, request.candidateId, request.targetPrice, request.notifyWhenBelowTarget)
        return watchlist_out(session, item)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{watched_id}", response_model=WatchlistItemOut)
def update_item(watched_id: int, request: UpdateWatchlistRequest, session: Session = Depends(get_session)) -> WatchlistItemOut:
    try:
        item = update_watchlist_item(
            session,
            watched_id,
            target_price=request.targetPrice,
            notify_when_below_target=request.notifyWhenBelowTarget,
            is_active=request.isActive,
        )
        return watchlist_out(session, item)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{watched_id}")
def delete_item(watched_id: int, session: Session = Depends(get_session)) -> dict[str, bool]:
    try:
        delete_watchlist_item(session, watched_id)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(session: Session = Depends(get_session)) -> RefreshResponse:
    return await refresh_watchlist(session)
