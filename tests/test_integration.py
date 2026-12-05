"""Integration tests mutate the cursor temporarily: only use a disposable test DB."""

from concurrent.futures import ThreadPoolExecutor
import os
from urllib.parse import urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app


TEST_API_KEY = "integration-test-key-" + "y" * 40


def _require_test_database():
    app_url = os.environ.get("DATABASE_URL")
    admin_url = os.environ.get("EDU_TEST_ADMIN_URL")
    if not app_url or not admin_url:
        pytest.skip("Set DATABASE_URL and EDU_TEST_ADMIN_URL for an isolated test database")
    if os.environ.get("EDU_TEST_ALLOW_MUTATION") != "YES":
        pytest.skip("Set EDU_TEST_ALLOW_MUTATION=YES only after confirming this is a disposable test DB")

    app_parts = urlsplit(app_url)
    admin_parts = urlsplit(admin_url)
    if (app_parts.hostname, app_parts.port, app_parts.path) != (
        admin_parts.hostname,
        admin_parts.port,
        admin_parts.path,
    ):
        pytest.fail("DATABASE_URL and EDU_TEST_ADMIN_URL must point to the same test database")
    return app_url, admin_url


@pytest.fixture

def integration_client(monkeypatch):
    app_url, admin_url = _require_test_database()
    monkeypatch.setenv("DATABASE_URL", app_url)
    monkeypatch.setenv("API_KEY", TEST_API_KEY)
    monkeypatch.delenv("API_KEY_PREV", raising=False)

    admin = psycopg.connect(admin_url, autocommit=True)
    original = admin.execute(
        "SELECT n_drawn, total, updated_at FROM edu.draw_cursor WHERE id = 1"
    ).fetchone()
    if original is None:
        admin.close()
        pytest.fail("Test database has no edu.draw_cursor row")
    original_n_drawn, total, original_updated_at = original
    if total < 11:
        admin.close()
        pytest.fail("Test database has too few sequence rows for integration tests")

    try:
        with TestClient(app) as client:
            yield client, admin, total
    finally:
        try:
            admin.execute(
                "UPDATE edu.draw_cursor SET n_drawn = %s, updated_at = %s WHERE id = 1",
                (original_n_drawn, original_updated_at),
            )
            restored = admin.execute(
                "SELECT n_drawn, updated_at FROM edu.draw_cursor WHERE id = 1"
            ).fetchone()
            if restored != (original_n_drawn, original_updated_at):
                raise AssertionError("Integration test did not restore the original cursor")
        finally:
            admin.close()


def _draw(client, n=1):
    response = client.post(
        "/draw",
        json={"n": n},
        headers={"X-API-Key": TEST_API_KEY},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.integration
def test_sample_has_no_duplicate_school_class_pairs_within_lap(integration_client):
    client, _, _ = integration_client
    rows = _draw(client, n=10)
    pairs = [(row["institution_id"], row["class_no"]) for row in rows]
    assert len(rows) == 10
    assert len(set(pairs)) == 10


@pytest.mark.integration
def test_twenty_parallel_calls_have_unique_draw_numbers(integration_client):
    client, _, _ = integration_client
    with ThreadPoolExecutor(max_workers=20) as executor:
        result_lists = list(executor.map(lambda _: _draw(client), range(20)))
    draw_numbers = [rows[0]["draw_no"] for rows in result_lists]
    assert len(draw_numbers) == 20
    assert len(set(draw_numbers)) == 20


@pytest.mark.integration
def test_three_draws_cross_the_lap_boundary_and_cursor_is_restored(integration_client):
    client, admin, total = integration_client
    admin.execute("UPDATE edu.draw_cursor SET n_drawn = total - 2 WHERE id = 1")

    rows = [_draw(client)[0] for _ in range(3)]
    assert [row["draw_no"] for row in rows] == [total - 2, total - 1, total]
    assert [row["lap"] for row in rows] == [0, 0, 1]
