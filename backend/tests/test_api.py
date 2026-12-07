def game_id(client, sku):
    items = client.get("/api/games", params={"page_size": 100}).json()["items"]
    return next(g["id"] for g in items if g["sku"] == sku)


def test_filter_by_category_and_players(client, seeded):
    body = client.get("/api/games", params={"category": "cooperative", "players": 2}).json()
    assert {g["title"] for g in body["items"]} == {"Pandemic", "Unlock! Escape Adventures"}


def test_available_filter(client, seeded):
    titles = {g["title"] for g in client.get("/api/games", params={"available": True}).json()["items"]}
    assert "Pandemic" not in titles
    assert "Catan" in titles


def test_pagination(client, seeded):
    body = client.get("/api/games", params={"page": 2, "page_size": 4}).json()
    assert body["total"] == 9
    assert len(body["items"]) == 4


def test_detail_shows_available_copies_and_active_loans(client, seeded):
    body = client.get(f"/api/games/{game_id(client, 'ASM-0004')}").json()
    assert body["copies_available"] == 0
    assert len(body["active_loans"]) == 2


def test_overdue_flag(client, seeded):
    body = client.get(f"/api/games/{game_id(client, 'ASM-0002')}").json()
    assert body["active_loans"][0]["overdue"] is True


def test_unknown_game_is_404(client, seeded):
    response = client.get("/api/games/9999")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_patch_trims_title(client, seeded):
    gid = game_id(client, "ASM-0001")
    response = client.patch(f"/api/games/{gid}", json={"title": "  Catan Junior  "})
    assert response.status_code == 200
    assert response.json()["title"] == "Catan Junior"


def test_patch_sku_is_refused(client, seeded):
    response = client.patch(f"/api/games/{game_id(client, 'ASM-0001')}", json={"sku": "ASM-9999"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "sku"


def test_patch_min_players_above_max(client, seeded):
    response = client.patch(f"/api/games/{game_id(client, 'ASM-0001')}", json={"min_players": 6})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "max_players"


def test_copies_cannot_go_below_active_loans(client, seeded):
    response = client.patch(f"/api/games/{game_id(client, 'ASM-0004')}", json={"copies_owned": 1})
    assert response.status_code == 409
    assert response.json()["errors"][0]["field"] == "copies_owned"


def test_lend_uses_default_due_date(client, seeded):
    response = client.post(f"/api/games/{game_id(client, 'ASM-0001')}/loans", json={"borrower_name": "lea"})
    assert response.status_code == 201
    assert response.json()["borrowed_at"] == "2026-12-06"
    assert response.json()["due_at"] == "2026-12-20"


def test_lend_due_date_in_the_past(client, seeded):
    response = client.post(
        f"/api/games/{game_id(client, 'ASM-0001')}/loans",
        json={"borrower_name": "lea", "due_at": "2026-12-01"},
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "due_at"


def test_lend_due_date_too_far(client, seeded):
    response = client.post(
        f"/api/games/{game_id(client, 'ASM-0001')}/loans",
        json={"borrower_name": "lea", "due_at": "2027-03-01"},
    )
    assert response.status_code == 422


def test_cannot_lend_without_free_copy(client, seeded):
    response = client.post(f"/api/games/{game_id(client, 'ASM-0004')}/loans", json={"borrower_name": "lea"})
    assert response.status_code == 409
    assert response.json()["code"] == "no_copy_available"


def test_cannot_return_twice(client, seeded):
    loan = client.post(f"/api/games/{game_id(client, 'ASM-0001')}/loans", json={"borrower_name": "lea"}).json()
    assert client.post(f"/api/loans/{loan['id']}/return").status_code == 200
    second = client.post(f"/api/loans/{loan['id']}/return")
    assert second.status_code == 409
    assert second.json()["code"] == "loan_already_returned"


# ---------- CR-1 ----------

def test_v1_payload_still_works_and_joins_existing_member(client, seeded):
    gid = game_id(client, "ASM-0007")
    response = client.post(f"/api/games/{gid}/loans", json={"borrower_name": " ALEX "})
    assert response.status_code == 201
    body = response.json()
    assert body["borrower_name"] == "ALEX"
    assert body["member"]["name"] == "alex"


def test_lend_without_name_or_member_is_refused(client, seeded):
    response = client.post(f"/api/games/{game_id(client, 'ASM-0001')}/loans", json={})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "borrower_name"