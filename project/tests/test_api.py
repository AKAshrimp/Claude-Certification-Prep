import httpx
import pytest

from mock_api.main import reset_state


@pytest.fixture
async def mock_client(mock_api_app):
    transport = httpx.ASGITransport(app=mock_api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://mock.test") as client:
        yield client


async def test_mock_users_returns_valid_list(mock_client):
    response = await mock_client.get("/users")
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Ada"


async def test_mock_validation_error_is_predictable(mock_client):
    response = await mock_client.get("/validation-error")
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "missing"


async def test_mock_flaky_is_deterministic(mock_client):
    reset_state()
    assert (await mock_client.get("/flaky")).status_code == 503
    assert (await mock_client.get("/flaky")).status_code == 200


async def test_mock_malformed_returns_invalid_json(mock_client):
    response = await mock_client.get("/malformed")
    assert response.status_code == 200
    with pytest.raises(ValueError):
        response.json()


async def test_mock_state_change_increments_counter(mock_client):
    reset_state()
    assert (await mock_client.post("/state-change")).json() == {"count": 1}
    assert (await mock_client.post("/state-change")).json() == {"count": 2}


async def test_run_lifecycle_waits_for_approval(mock_api_app):
    from qa_agent.api import app as api_app

    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://qa.test") as client:
        created = await client.post("/runs", json={"requirement": "test the state-change endpoint"})
        assert created.status_code == 202
        run_id = created.json()["run_id"]
        assert (await client.get(f"/runs/{run_id}")).json()["status"] == "awaiting_approval"
        approved = await client.post(f"/runs/{run_id}/approval", json={"approval": "approve"})
        assert approved.status_code == 200
        assert approved.json()["status"] in {"completed", "failed"}
        report = await client.get(f"/runs/{run_id}/report")
        assert report.status_code == 200
        assert report.json()["run_id"] == run_id
