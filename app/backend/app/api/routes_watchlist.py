from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.schemas import (
    AddByUrlRequest,
    AddWatchlistRequest,
    CreateWatchlistCollectionRequest,
    PreviewByUrlRequest,
    ProductCandidateOut,
    RefreshResponse,
    UpdateWatchlistCollectionRequest,
    UpdateWatchlistRequest,
    WatchlistCollectionOut,
    WatchlistItemOut,
)
from app.services.watchlist_service import (
    add_to_watchlist,
    add_watched_product_by_url,
    collection_out,
    create_collection,
    delete_collection,
    delete_watchlist_item,
    list_collections,
    list_watchlist,
    preview_product_by_url,
    refresh_watchlist,
    update_collection,
    update_watchlist_item,
    watchlist_out,
)


router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[WatchlistItemOut])
def get_watchlist(session: Session = Depends(get_session)) -> list[WatchlistItemOut]:
    return list_watchlist(session)


@router.get("/collections", response_model=list[WatchlistCollectionOut])
def get_collections(session: Session = Depends(get_session)) -> list[WatchlistCollectionOut]:
    return list_collections(session)


@router.post("/collections", response_model=WatchlistCollectionOut)
def add_collection(request: CreateWatchlistCollectionRequest, session: Session = Depends(get_session)) -> WatchlistCollectionOut:
    try:
        collection = create_collection(session, request.name, request.color)
        return collection_out(session, collection)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/collections/{collection_id}", response_model=WatchlistCollectionOut)
def patch_collection(collection_id: int, request: UpdateWatchlistCollectionRequest, session: Session = Depends(get_session)) -> WatchlistCollectionOut:
    try:
        collection = update_collection(session, collection_id, name=request.name, color=request.color)
        return collection_out(session, collection)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/collections/{collection_id}")
def remove_collection(collection_id: int, session: Session = Depends(get_session)) -> dict[str, bool]:
    try:
        delete_collection(session, collection_id)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=WatchlistItemOut)
def add_item(request: AddWatchlistRequest, session: Session = Depends(get_session)) -> WatchlistItemOut:
    try:
        item = add_to_watchlist(
            session,
            request.candidateId,
            request.targetPrice,
            request.notifyWhenBelowTarget,
            request.collectionId,
            request.tagIds,
        )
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
            collection_id=request.collectionId,
            update_collection="collectionId" in request.model_fields_set,
            tag_ids=request.tagIds,
            update_tags="tagIds" in request.model_fields_set,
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


@router.post("/preview-url", response_model=ProductCandidateOut)
async def preview_url(request: PreviewByUrlRequest, session: Session = Depends(get_session)) -> ProductCandidateOut:
    try:
        return await preview_product_by_url(session, request.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/add-by-url", response_model=WatchlistItemOut)
async def add_by_url(request: AddByUrlRequest, session: Session = Depends(get_session)) -> WatchlistItemOut:
    try:
        item = await add_watched_product_by_url(
            session,
            request.url,
            request.targetPrice,
            request.notifyWhenBelowTarget,
            request.collectionId,
            request.tagIds,
        )
        return watchlist_out(session, item)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
