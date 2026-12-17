import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.datastore import store


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_state(tmp_path, monkeypatch):

    # Keep test logs separate from the real action log.
    monkeypatch.setattr(
        "app.datastore.ACTION_LOG",
        tmp_path / "actions_log.jsonl"
    )

    store.reset()

    yield

    store.reset()


@pytest.fixture
def call(client):

    def invoke(tool, caller_id, role, **args):

        response = client.post(
            f"/tools/{tool}",
            json={
                "caller_id": caller_id,
                "role": role,
                "args": args
            }
        )

        assert response.status_code == 200

        body = response.json()

        assert isinstance(body["ok"], bool)

        return body

    return invoke