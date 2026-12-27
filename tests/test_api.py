import pytest

EXPECTED_FIELDS = {
    "draw_no",
    "lap",
    "class_no",
    "institution_id",
    "full_name",
    "short_name",
    "region",
    "municipality",
    "locality",
    "address",
    "olympiad_city_id",
    "olympiad_city",
}


def test_health_is_public(api_client):
    client, _ = api_client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_draw_requires_a_valid_api_key(api_client):
    client, pool = api_client
    assert client.post("/draw", json={"n": 1}).status_code == 401
    assert (
        client.post("/draw", json={"n": 1}, headers={"X-API-Key": "incorrect"}).status_code
        == 401
    )
    assert pool.calls == []


def test_draw_accepts_the_current_key_and_returns_public_fields(api_client, test_api_key_value):
    client, _ = api_client
    response = client.post("/draw", json={"n": 1}, headers={"X-API-Key": test_api_key_value})
    assert response.status_code == 200
    assert set(response.json()[0]) == EXPECTED_FIELDS
    assert 8 <= response.json()[0]["class_no"] <= 11
    assert "seq_pos" not in response.json()[0]


@pytest.mark.parametrize("n", [0, 11, -1])
def test_draw_rejects_out_of_range_n(api_client, test_api_key_value, n):
    client, pool = api_client
    response = client.post("/draw", json={"n": n}, headers={"X-API-Key": test_api_key_value})
    assert response.status_code == 422
    assert pool.calls == []


def test_draw_defaults_n_to_one(api_client, test_api_key_value):
    client, pool = api_client
    response = client.post("/draw", headers={"X-API-Key": test_api_key_value})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert pool.calls == [(1,)]


def test_draw_defaults_n_to_one_when_body_is_empty(api_client, test_api_key_value):
    client, pool = api_client
    response = client.post("/draw", json={}, headers={"X-API-Key": test_api_key_value})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert pool.calls == [(1,)]
