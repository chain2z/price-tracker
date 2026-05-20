import json
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.database import get_session
from app.schemas import SearchRequest, SearchResponse
from app.services.search_service import clear_search_cache, search_products, stream_search_products


router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest, session: Session = Depends(get_session)) -> SearchResponse:
    query = unquote(request.query)
    if not query.strip():
        raise HTTPException(status_code=400, detail="กรุณากรอกคำค้นหา")
    return await search_products(session, query, None, request.stores, top_k=request.topK, storage_query=request.query)


@router.post("/search/stream")
async def search_stream(request: SearchRequest, session: Session = Depends(get_session)) -> StreamingResponse:
    query = unquote(request.query)
    if not query.strip():
        raise HTTPException(status_code=400, detail="à¸à¸£à¸¸à¸“à¸²à¸à¸£à¸­à¸à¸„à¸³à¸„à¹‰à¸™à¸«à¸²")

    async def lines():
        async for event in stream_search_products(session, query, None, request.stores, top_k=request.topK, storage_query=request.query):
            yield json.dumps(event, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@router.post("/search/cache/clear")
def clear_search_response_cache() -> dict[str, int | bool]:
    return {"ok": True, "cleared": clear_search_cache()}
