from collections.abc import Generator
from sqlmodel import Session, SQLModel, create_engine, select

from app.config import get_settings
from app.models import Setting, Store
from app.utils.time import utc_now


settings = get_settings()
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


DEFAULT_STORES = [
    ("Lotus's Thailand", "lotus", "https://www.lotuss.com/th"),
    ("Watsons Thailand", "watsons", "https://www.watsons.co.th"),
    ("Big C Thailand", "bigc", "https://www.bigc.co.th"),
]

DEFAULT_SETTINGS = {
    "refreshIntervalHours": "6",
    "defaultViewMode": "card",
    "maxCandidatesPerStore": "3",
    "searchCacheTtlMinutes": "45",
    "useApproximateLocation": "false",
    "province": "",
    "postalCode": "",
    "locationNote": "",
    "enabledStores": "lotus,watsons,bigc",
}


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        for name, slug, base_url in DEFAULT_STORES:
            existing = session.exec(select(Store).where(Store.slug == slug)).first()
            if not existing:
                session.add(
                    Store(
                        name=name,
                        slug=slug,
                        base_url=base_url,
                        enabled=True,
                        adapter_status="mock",
                    )
                )
        for key, value in DEFAULT_SETTINGS.items():
            existing = session.exec(select(Setting).where(Setting.key == key)).first()
            if not existing:
                session.add(Setting(key=key, value=value, updated_at=utc_now()))
        session.commit()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
