import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.models import ProductCandidate, Store, WatchlistCollection
from app.services.watchlist_service import (
    add_to_watchlist,
    delete_collection,
    update_watchlist_item,
    watchlist_out,
)


@pytest.fixture()
def session() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Store(name="Lotus's Thailand", slug="lotus", base_url="https://www.lotuss.com/th"))
        session.add(Store(name="Watsons Thailand", slug="watsons", base_url="https://www.watsons.co.th"))
        session.add(WatchlistCollection(name="Lotus's Thailand", color="#00a0b0", is_system=True, store_slug="lotus"))
        session.add(WatchlistCollection(name="Watsons Thailand", color="#0f766e", is_system=True, store_slug="watsons"))
        session.add(WatchlistCollection(name="Skin care", color="#2563eb"))
        session.add(
            ProductCandidate(
                search_session_id=1,
                store_slug="lotus",
                title="Vaseline Lotion",
                normalized_title="vaseline lotion",
                product_url="https://example.com/vaseline",
                current_price=129,
            )
        )
        session.commit()
        yield session


def test_store_tag_is_auto_applied_and_unremovable(session: Session) -> None:
    candidate = session.get(ProductCandidate, 1)
    skin_care = session.get(WatchlistCollection, 3)

    item = add_to_watchlist(session, candidate.id, None, True, tag_ids=[skin_care.id])
    output = watchlist_out(session, item)
    lotus_tag = next(tag for tag in output.tags if tag.storeSlug == "lotus")

    assert lotus_tag.isSystem is True
    assert lotus_tag.id in output.tagIds
    assert skin_care.id in output.tagIds

    update_watchlist_item(session, item.id, tag_ids=[], update_tags=True)
    updated = watchlist_out(session, item)

    assert lotus_tag.id in updated.tagIds
    assert skin_care.id not in updated.tagIds


def test_store_tag_cannot_be_used_for_another_store(session: Session) -> None:
    candidate = session.get(ProductCandidate, 1)
    watsons_tag = session.get(WatchlistCollection, 2)
    item = add_to_watchlist(session, candidate.id, None, True)

    with pytest.raises(ValueError, match="Store tags can only be used"):
        update_watchlist_item(session, item.id, tag_ids=[watsons_tag.id], update_tags=True)


def test_store_tag_cannot_be_deleted(session: Session) -> None:
    lotus_tag = session.get(WatchlistCollection, 1)

    with pytest.raises(ValueError, match="cannot be deleted"):
        delete_collection(session, lotus_tag.id)
