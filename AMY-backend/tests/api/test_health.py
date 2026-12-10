def test_root(client):
    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["application"] == "AMY"
    assert data["data"]["api"] == "/api/v1"


def test_health(client):
    data = client.get("/api/v1/health").json()["data"]

    assert data["status"] == "healthy"
    assert data["services"]["database"] == "ok"
    assert data["services"]["ai"] == "mock"
    body = str(data).lower()
    for vendor in ("openai", "claude", "anthropic", "gemini"):
        assert vendor not in body


def test_metrics_endpoint(client):
    client.get("/api/v1/health")
    body = client.get("/metrics").text
    assert "amy_http_requests_total" in body
