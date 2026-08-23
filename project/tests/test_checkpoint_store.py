import json

from qa_agent.checkpoint_store import CheckpointStore


def test_checkpoint_store_round_trips_state_without_sensitive_payload(tmp_path):
    store = CheckpointStore(tmp_path)
    store.save("run-1", {
        "run_id": "run-1",
        "requirement": "use token=super-secret to test /users",
        "test_cases": [{"body": {"password": "super-secret"}, "path": "/users"}],
        "current_response": {"body_preview": "Authorization: Bearer super-secret"},
        "status": "awaiting_approval",
    })

    loaded = store.load("run-1")

    assert loaded["requirement"] != "use token=super-secret to test /users"
    assert loaded["test_cases"][0]["body"] == "[REDACTED]"
    assert loaded["current_response"]["body_preview"] == "[REDACTED]"
    assert "super-secret" not in json.dumps(loaded)
