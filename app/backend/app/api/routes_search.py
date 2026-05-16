from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.schemas import SearchRequest, SearchResponse
from app.services.search_service import search_products


router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest, session: Session = Depends(get_session)) -> SearchResponse:
    query = unquote(request.query)
    if not query.strip():
        raise HTTPException(status_code=400, detail="กรุณากรอกคำค้นหา")
    return await search_products(session, query, None, request.stores, top_k=request.topK, storage_query=request.query)
