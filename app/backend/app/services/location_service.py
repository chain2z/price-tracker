from sqlmodel import Session, select

from app.adapters.base import LocationContext
from app.models import Setting


def get_location_context(session: Session) -> LocationContext:
    rows = session.exec(select(Setting)).all()
    values = {row.key: row.value for row in rows}
    # IP-based location is intentionally not used in v1: it can be inaccurate,
    # may require an external service, and may not match store delivery zones.
    return LocationContext(
        use_approximate_location=values.get("useApproximateLocation") == "true",
        province=values.get("province") or None,
        postal_code=values.get("postalCode") or None,
        location_note=values.get("locationNote") or None,
    )
