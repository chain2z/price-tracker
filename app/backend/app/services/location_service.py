from sqlmodel import Session

from app.adapters.base import LocationContext


def get_location_context(session: Session) -> LocationContext:
    return LocationContext()
