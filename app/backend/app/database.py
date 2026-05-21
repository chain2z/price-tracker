from collections.abc import Generator
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select

from app.config import get_settings
from app.models import Store, WatchlistCollection
from app.utils.time import utc_now


settings = get_settings()
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


DEFAULT_STORES = [
    ("Lotus's Thailand", "lotus", "https://www.lotuss.com/th"),
    ("Watsons Thailand", "watsons", "https://www.watsons.co.th"),
    ("Big C Thailand", "bigc", "https://www.bigc.co.th"),
    ("Tops Thailand", "tops", "https://www.tops.co.th/th"),
    ("Konvy", "konvy", "https://www.konvy.com"),
]


DEFAULT_COLLECTIONS = [
    ("สกินแคร์", "#00a0b0"),
    ("ของใช้บ้าน", "#0f766e"),
    ("โปรรอซื้อ", "#d97706"),
]

STORE_TAG_COLORS = {
    "lotus": "#00a0b0",
    "watsons": "#0f766e",
    "bigc": "#d97706",
    "tops": "#7c3aed",
    "konvy": "#dc2626",
}


def _ensure_watchlist_columns() -> None:
    with engine.begin() as connection:
        rows = connection.execute(text("PRAGMA table_info(watched_products)")).mappings().all()
        columns = {row["name"] for row in rows}
        if rows and "collection_id" not in columns:
            connection.execute(text("ALTER TABLE watched_products ADD COLUMN collection_id INTEGER"))


def _ensure_collection_columns() -> None:
    with engine.begin() as connection:
        rows = connection.execute(text("PRAGMA table_info(watchlist_collections)")).mappings().all()
        columns = {row["name"] for row in rows}
        if rows and "is_system" not in columns:
            connection.execute(text("ALTER TABLE watchlist_collections ADD COLUMN is_system BOOLEAN NOT NULL DEFAULT 0"))
        if rows and "store_slug" not in columns:
            connection.execute(text("ALTER TABLE watchlist_collections ADD COLUMN store_slug VARCHAR"))


def _migrate_legacy_watchlist_tags() -> None:
    with engine.begin() as connection:
        rows = connection.execute(text("PRAGMA table_info(watched_products)")).mappings().all()
        columns = {row["name"] for row in rows}
        if "collection_id" not in columns:
            return
        connection.execute(
            text(
                """
                INSERT OR IGNORE INTO watchlist_item_tags (watched_product_id, collection_id, created_at)
                SELECT id, collection_id, CURRENT_TIMESTAMP
                FROM watched_products
                WHERE collection_id IS NOT NULL
                """
            )
        )


def _ensure_store_tags() -> None:
    with Session(engine) as session:
        for name, slug, _base_url in DEFAULT_STORES:
            collection = session.exec(select(WatchlistCollection).where(WatchlistCollection.store_slug == slug)).first()
            if not collection:
                collection = session.exec(select(WatchlistCollection).where(WatchlistCollection.name == name)).first()
            if collection:
                collection.name = name
                collection.color = STORE_TAG_COLORS.get(slug, collection.color)
                collection.is_system = True
                collection.store_slug = slug
                collection.updated_at = utc_now()
            else:
                collection = WatchlistCollection(
                    name=name,
                    color=STORE_TAG_COLORS.get(slug, "#0f766e"),
                    is_system=True,
                    store_slug=slug,
                    updated_at=utc_now(),
                )
            session.add(collection)
        session.commit()


def _apply_store_tags_to_watchlist() -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT OR IGNORE INTO watchlist_item_tags (watched_product_id, collection_id, created_at)
                SELECT watched_products.id, watchlist_collections.id, CURRENT_TIMESTAMP
                FROM watched_products
                JOIN watchlist_collections
                    ON watchlist_collections.store_slug = watched_products.store_slug
                WHERE watchlist_collections.is_system = 1
                """
            )
        )


def _dedupe_watchlist_by_url() -> None:
    """One-shot merge of WatchedProduct rows that share a product_url.
    Keeps the oldest row, reassigns snapshots and tag-links from the others,
    then deletes the duplicates. New duplicates are prevented at the service
    layer in add_to_watchlist / add_watched_product_by_url."""
    with engine.begin() as connection:
        duplicate_groups = connection.execute(
            text(
                """
                SELECT product_url
                FROM watched_products
                GROUP BY product_url
                HAVING COUNT(*) > 1
                """
            )
        ).all()
        for (product_url,) in duplicate_groups:
            rows = connection.execute(
                text(
                    "SELECT id FROM watched_products WHERE product_url = :url "
                    "ORDER BY created_at ASC, id ASC"
                ),
                {"url": product_url},
            ).all()
            ids = [row[0] for row in rows]
            survivor_id, duplicate_ids = ids[0], ids[1:]
            placeholders = ",".join(str(i) for i in duplicate_ids)
            connection.execute(
                text(
                    f"UPDATE price_snapshots SET watched_product_id = :survivor "
                    f"WHERE watched_product_id IN ({placeholders})"
                ),
                {"survivor": survivor_id},
            )
            # Reassign tag links, then drop any duplicates that now collide
            # with existing links on the survivor.
            connection.execute(
                text(
                    f"UPDATE OR IGNORE watchlist_item_tags SET watched_product_id = :survivor "
                    f"WHERE watched_product_id IN ({placeholders})"
                ),
                {"survivor": survivor_id},
            )
            connection.execute(
                text(
                    f"DELETE FROM watchlist_item_tags WHERE watched_product_id IN ({placeholders})"
                )
            )
            connection.execute(
                text(f"DELETE FROM watched_products WHERE id IN ({placeholders})")
            )


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _ensure_watchlist_columns()
    _ensure_collection_columns()
    _migrate_legacy_watchlist_tags()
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
        for name, color in DEFAULT_COLLECTIONS:
            existing = session.exec(select(WatchlistCollection).where(WatchlistCollection.name == name)).first()
            if not existing:
                session.add(WatchlistCollection(name=name, color=color, updated_at=utc_now()))
        session.commit()
    _ensure_store_tags()
    _dedupe_watchlist_by_url()
    _apply_store_tags_to_watchlist()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
