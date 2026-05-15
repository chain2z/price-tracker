from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.models import Store
from app.schemas import StoreOut


router = APIRouter(prefix="/api/stores", tags=["stores"])


@router.get("", response_model=list[StoreOut])
def list_stores(session: Session = Depends(get_session)) -> list[StoreOut]:
    rows = session.exec(select(Store).order_by(Store.id)).all()
    return [
        StoreOut(
            id=row.id or 0,
            name=row.name,
            slug=row.slug,
            baseUrl=row.base_url,
            enabled=row.enabled,
            adapterStatus=row.adapter_status,
            lastCheckedAt=row.last_checked_at,
        )
        for row in rows
    ]
