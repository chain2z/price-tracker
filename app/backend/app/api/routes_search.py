from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.schemas import SearchRequest, SearchResponse
from app.services.search_service import search_products


router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest, session: Session = Depends(get_session)) -> SearchResponse:
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="กรุณากรอกคำค้นหา")
    return await search_products(session, request.query, request.category, request.stores)
