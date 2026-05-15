from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.models import Setting
from app.schemas import SettingsOut, UpdateSettingsRequest
from app.utils.time import utc_now


router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def get_settings(session: Session = Depends(get_session)) -> SettingsOut:
    rows = session.exec(select(Setting)).all()
    return SettingsOut(**{row.key: row.value for row in rows})


@router.patch("", response_model=SettingsOut)
def update_settings(request: UpdateSettingsRequest, session: Session = Depends(get_session)) -> SettingsOut:
    for key, value in request.settings.items():
        row = session.exec(select(Setting).where(Setting.key == key)).first()
        if row:
            row.value = value
            row.updated_at = utc_now()
        else:
            row = Setting(key=key, value=value, updated_at=utc_now())
        session.add(row)
    session.commit()
    rows = session.exec(select(Setting)).all()
    return SettingsOut(**{row.key: row.value for row in rows})
