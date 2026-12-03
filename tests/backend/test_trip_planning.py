"""Trip itinerary, packing list, and Planner → trip conversion."""

from app.services.trip_planning_service import infer_trip_types, suggest_packing

TRIP = {"title": "Coorg Weekend", "start_date": "2026-09-01", "end_date": "2026-09-03", "status": "planned"}


def _signup_and_login(client, email: str) -> dict:
    client.post(
        "/api/v1/auth/signup",
        json={"first_name": "Other", "last_name": "User", "email": email, "password": "Secret@123"},
    )
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Secret@123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_trip(client, headers, **overrides) -> int:
    return client.post("/api/v1/trips", json={**TRIP, **overrides}, headers=headers).json()["id"]


def _add_collaborator(client, owner_headers, trip_id: int, email: str, role: str) -> dict:
    headers = _signup_and_login(client, email)
    invite = client.post(
        f"/api/v1/trips/{trip_id}/collaborators", json={"email": email, "role": role}, headers=owner_headers
    ).json()
    client.post(f"/api/v1/trips/{trip_id}/collaborators/{invite['id']}/accept", headers=headers)
    return headers


def _generate_plan(client, headers, days=3, destination="Coorg") -> dict:
    payload = {
        "origin": "Bangalore", "destination": destination, "days": days,
        "people": 2, "budget": 15000, "travel_style": "adventure", "interests": ["nature"],
    }
    return client.post("/api/v1/planner/generate", json=payload, headers=headers).json()


# --- Itinerary -------------------------------------------------------------------------

def test_itinerary_crud_and_ordering(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    base = f"/api/v1/trips/{trip_id}/itinerary"

    a = client.post(base, json={"day_number": 1, "title": "Abbey Falls", "kind": "place", "start_time": "09:30"}, headers=auth_headers)
    assert a.status_code == 201
    b = client.post(base, json={"day_number": 1, "title": "Coffee estate walk"}, headers=auth_headers).json()
    client.post(base, json={"day_number": 2, "title": "Raja's Seat", "kind": "place"}, headers=auth_headers)
    a = a.json()
    assert (a["order_index"], b["order_index"]) == (0, 1)

    items = client.get(base, headers=auth_headers).json()
    assert [i["title"] for i in items] == ["Abbey Falls", "Coffee estate walk", "Raja's Seat"]

    reordered = client.put(f"{base}/days/1/order", json={"item_ids": [b["id"], a["id"]]}, headers=auth_headers)
    assert reordered.status_code == 200
    assert [i["title"] for i in reordered.json()][:2] == ["Coffee estate walk", "Abbey Falls"]

    moved = client.patch(f"{base}/{a['id']}", json={"day_number": 2, "start_time": None}, headers=auth_headers)
    assert moved.status_code == 200
    assert moved.json()["day_number"] == 2 and moved.json()["start_time"] is None

    assert client.delete(f"{base}/{b['id']}", headers=auth_headers).status_code == 204
    assert len(client.get(base, headers=auth_headers).json()) == 2


def test_itinerary_rejects_day_outside_trip_and_bad_input(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    base = f"/api/v1/trips/{trip_id}/itinerary"
    assert client.post(base, json={"day_number": 4, "title": "Too late"}, headers=auth_headers).status_code == 422
    assert client.post(base, json={"day_number": 1, "title": "x", "start_time": "25:00"}, headers=auth_headers).status_code == 422
    item = client.post(base, json={"day_number": 1, "title": "Ok"}, headers=auth_headers).json()
    assert client.patch(f"{base}/{item['id']}", json={"title": None}, headers=auth_headers).status_code == 422
    # Reorder must list the day's items exactly.
    assert client.put(f"{base}/days/1/order", json={"item_ids": []}, headers=auth_headers).status_code == 422


def test_itinerary_permissions(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    base = f"/api/v1/trips/{trip_id}/itinerary"
    client.post(base, json={"day_number": 1, "title": "Owner item"}, headers=auth_headers)

    viewer = _add_collaborator(client, auth_headers, trip_id, "viewer@example.com", "viewer")
    editor = _add_collaborator(client, auth_headers, trip_id, "editor@example.com", "editor")
    outsider = _signup_and_login(client, "outsider@example.com")

    assert len(client.get(base, headers=viewer).json()) == 1
    assert client.post(base, json={"day_number": 1, "title": "Nope"}, headers=viewer).status_code == 403
    assert client.post(base, json={"day_number": 2, "title": "Editor item"}, headers=editor).status_code == 201
    assert client.get(base, headers=outsider).status_code == 404
    assert client.post(base, json={"day_number": 1, "title": "x"}, headers=outsider).status_code == 404


def test_item_from_another_trip_is_not_found(client, auth_headers):
    trip_a = _create_trip(client, auth_headers)
    trip_b = _create_trip(client, auth_headers, title="Other")
    item = client.post(f"/api/v1/trips/{trip_a}/itinerary", json={"day_number": 1, "title": "A"}, headers=auth_headers).json()
    assert client.delete(f"/api/v1/trips/{trip_b}/itinerary/{item['id']}", headers=auth_headers).status_code == 404


def test_import_plan_into_existing_trip(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    plan = _generate_plan(client, auth_headers, days=3)
    base = f"/api/v1/trips/{trip_id}/itinerary"
    client.post(base, json={"day_number": 1, "title": "Keep me"}, headers=auth_headers)

    merged = client.post(f"{base}/import-plan", json={"plan_id": plan["id"]}, headers=auth_headers)
    assert merged.status_code == 200
    assert len(merged.json()) == 1 + 9  # 3 days x 3 activities
    assert merged.json()[0]["title"] == "Keep me"

    replaced = client.post(f"{base}/import-plan", json={"plan_id": plan["id"], "replace": True}, headers=auth_headers)
    assert len(replaced.json()) == 9

    long_plan = _generate_plan(client, auth_headers, days=5)
    assert client.post(f"{base}/import-plan", json={"plan_id": long_plan["id"]}, headers=auth_headers).status_code == 422

    other = _signup_and_login(client, "other@example.com")
    other_plan = _generate_plan(client, other, days=2)
    assert client.post(f"{base}/import-plan", json={"plan_id": other_plan["id"]}, headers=auth_headers).status_code == 404


# --- Planner → trip --------------------------------------------------------------------

def test_save_plan_as_trip(client, auth_headers):
    plan = _generate_plan(client, auth_headers, days=3)
    response = client.post(
        f"/api/v1/planner/{plan['id']}/save-as-trip", json={"start_date": "2026-10-10"}, headers=auth_headers
    )
    assert response.status_code == 201
    trip = response.json()
    assert trip["title"] == "Coorg trip"
    assert (trip["start_date"], trip["end_date"]) == ("2026-10-10", "2026-10-12")
    assert trip["cover_image_url"].startswith("https://picsum.photos/seed/")

    itinerary = client.get(f"/api/v1/trips/{trip['id']}/itinerary", headers=auth_headers).json()
    assert len(itinerary) == 9
    assert {i["day_number"] for i in itinerary} == {1, 2, 3}

    packing = client.get(f"/api/v1/trips/{trip['id']}/packing", headers=auth_headers).json()
    labels = {i["label"] for i in packing}
    assert "Warm jacket" in labels  # Coorg → mountain
    assert "Trekking shoes" in labels  # adventure style

    plans = client.get("/api/v1/planner", headers=auth_headers).json()
    assert plans[0]["trip_id"] == trip["id"]

    again = client.post(f"/api/v1/planner/{plan['id']}/save-as-trip", json={"start_date": "2026-10-10"}, headers=auth_headers)
    assert again.status_code == 409


def test_save_plan_links_matching_destination(client, auth_headers):
    destination = client.post(
        "/api/v1/destinations",
        json={"name": "Coorg", "country": "India", "state": "Karnataka", "latitude": 12.42, "longitude": 75.74, "status": "wishlist"},
        headers=auth_headers,
    ).json()
    plan = _generate_plan(client, auth_headers)
    trip = client.post(
        f"/api/v1/planner/{plan['id']}/save-as-trip",
        json={"start_date": "2026-10-10", "title": "Coorg getaway", "generate_packing": False},
        headers=auth_headers,
    ).json()
    assert trip["title"] == "Coorg getaway"
    assert trip["destination_ids"] == [destination["id"]]
    assert client.get(f"/api/v1/trips/{trip['id']}/packing", headers=auth_headers).json() == []


def test_cannot_save_someone_elses_plan(client, auth_headers):
    other = _signup_and_login(client, "other@example.com")
    plan = _generate_plan(client, other)
    response = client.post(f"/api/v1/planner/{plan['id']}/save-as-trip", json={"start_date": "2026-10-10"}, headers=auth_headers)
    assert response.status_code == 404


# --- Packing ---------------------------------------------------------------------------

def test_packing_crud_generate_and_unpack(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    base = f"/api/v1/trips/{trip_id}/packing"

    item = client.post(base, json={"category": "Gear", "label": "  Binoculars ", "quantity": 1}, headers=auth_headers)
    assert item.status_code == 201
    item = item.json()
    assert item["label"] == "Binoculars" and item["packed"] is False

    toggled = client.patch(f"{base}/{item['id']}", json={"packed": True}, headers=auth_headers)
    assert toggled.json()["packed"] is True

    generated = client.post(f"{base}/generate", json={"trip_types": ["beach"]}, headers=auth_headers).json()
    labels = [i["label"] for i in generated]
    assert "Binoculars" in labels and "Swimwear" in labels
    assert len(labels) == len(set(labels))

    # Generating again adds nothing new (no duplicates).
    again = client.post(f"{base}/generate", json={"trip_types": ["beach"]}, headers=auth_headers).json()
    assert len(again) == len(generated)

    replaced = client.post(f"{base}/generate", json={"trip_types": ["city"], "replace": True}, headers=auth_headers).json()
    labels = [i["label"] for i in replaced]
    assert "Binoculars" not in labels and "Swimwear" not in labels and "Day bag" in labels

    client.patch(f"{base}/{replaced[0]['id']}", json={"packed": True}, headers=auth_headers)
    unpacked = client.post(f"{base}/unpack-all", headers=auth_headers).json()
    assert not any(i["packed"] for i in unpacked)

    assert client.delete(f"{base}/{replaced[0]['id']}", headers=auth_headers).status_code == 204
    assert client.patch(f"{base}/{replaced[1]['id']}", json={"quantity": 0}, headers=auth_headers).status_code == 422


def test_packing_permissions(client, auth_headers):
    trip_id = _create_trip(client, auth_headers)
    base = f"/api/v1/trips/{trip_id}/packing"
    viewer = _add_collaborator(client, auth_headers, trip_id, "viewer@example.com", "viewer")
    outsider = _signup_and_login(client, "outsider@example.com")

    assert client.get(base, headers=viewer).status_code == 200
    assert client.post(base, json={"label": "x"}, headers=viewer).status_code == 403
    assert client.post(f"{base}/generate", json={}, headers=viewer).status_code == 403
    assert client.get(base, headers=outsider).status_code == 404


def test_packing_rules():
    assert set(infer_trip_types(["Goa", "beach"])) == {"beach"}
    assert "mountain" in infer_trip_types(["Ladakh"])
    assert infer_trip_types(["Somewhere"]) == []

    short = {label: qty for _, label, qty in suggest_packing(2, [])}
    assert short["T-shirts / tops"] == 2 and "First-aid kit" not in short
    long = {label: qty for _, label, qty in suggest_packing(10, ["business"])}
    assert long["T-shirts / tops"] == 7 and "Laundry bag" in long and long["Formal outfits"] == 5
