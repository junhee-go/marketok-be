def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_db_created_on_startup(client, tmp_path):
    assert (tmp_path / "test.db").exists()


def test_cors_allows_local_fe(client):
    r = client.get("/api/health", headers={"Origin": "http://localhost:5178"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5178"
