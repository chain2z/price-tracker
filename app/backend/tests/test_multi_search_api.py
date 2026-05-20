import json

from fastapi.testclient import TestClient

from app.main import app


def test_multi_search_stream_returns_each_item_results():
    with TestClient(app) as client:
        client.post("/api/search/cache/clear")
        response = client.post(
            "/api/search/multi/stream",
            json={
                "items": [
                    {"itemId": "first", "query": "vaslene body washer cream"},
                    {"itemId": "second", "query": "biore"},
                ],
                "stores": ["lotus", "watsons"],
                "topK": 2,
            },
        )

    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    assert events[0]["type"] == "multi_start"
    assert {item["itemId"] for item in events[0]["items"]} == {"first", "second"}

    store_results = [event for event in events if event["type"] == "multi_store_result"]
    assert {(event["itemId"], event["storeSlug"]) for event in store_results} == {
        ("first", "lotus"),
        ("first", "watsons"),
        ("second", "lotus"),
        ("second", "watsons"),
    }

    done_items = {event["itemId"]: event["response"] for event in events if event["type"] == "multi_item_done"}
    assert set(done_items) == {"first", "second"}
    assert all(done_items[item_id]["resultsByStore"]["lotus"] for item_id in done_items)
    assert events[-1]["type"] == "multi_done"
    assert set(events[-1]["responses"]) == {"first", "second"}
