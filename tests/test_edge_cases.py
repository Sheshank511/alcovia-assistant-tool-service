import pytest

from app.datastore import store


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"caller_id": "ST001"},
        {
            "caller_id": "ST001",
            "role": "admin",
            "args": {}
        },
        {
            "caller_id": 123,
            "role": "teen",
            "args": {}
        },
        {
            "caller_id": "ST001",
            "role": "teen",
            "args": []
        },
        {
            "caller_id": "ST001",
            "role": "teen",
            "args": {},
            "admin": True
        }
    ]
)
def test_invalid_request_envelope(client, body):

    response = client.post(
        "/tools/list_students",
        json=body
    )

    result = response.json()

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "tool,args",
    [
        ("get_roadmap", {}),
        ("get_roadmap", {"student_id": 123}),
        ("get_roadmap", {"student_id": ""}),
        (
            "list_sessions",
            {
                "student_id": "ST001",
                "status": "tomorrow"
            }
        ),
        (
            "list_sessions",
            {
                "student_id": "ST001",
                "include_internal_notes": True
            }
        ),
        (
            "get_progress",
            {
                "student_id": "ST001",
                "from": "invalid-date"
            }
        ),
        (
            "get_progress",
            {
                "student_id": "ST001",
                "from": "2026-12-21",
                "to": "2026-12-01"
            }
        ),
        (
            "log_feedback",
            {
                "student_id": "ST001",
                "text": "   "
            }
        ),
        (
            "escalate_to_coach",
            {
                "student_id": "ST001",
                "reason": "",
                "summary": "Help"
            }
        )
    ]
)
def test_invalid_tool_arguments(call, tool, args):

    result = call(
        tool, "ST001", "teen", **args
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"
    assert store.actions == []


def test_unknown_tool(call):

    result = call(
        "delete_student", "ST001", "teen"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "not_found"


def test_malformed_json(client):

    response = client.post(
        "/tools/list_students",
        content="{broken json",
        headers={
            "Content-Type": "application/json"
        }
    )

    result = response.json()

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"


def test_tool_discovery(client):

    response = client.get("/tools")

    assert response.status_code == 200

    definitions = response.json()

    expected = {
        "list_students",
        "get_roadmap",
        "list_sessions",
        "get_progress",
        "search_faqs",
        "reschedule_session",
        "escalate_to_coach",
        "log_feedback"
    }

    assert len(definitions) == 8

    assert {
        tool["name"]
        for tool in definitions
    } == expected

    for tool in definitions:

        assert tool["description"]
        assert tool["parameters"]["type"] == "object"
        assert "properties" in tool["parameters"]


def test_progress_schema_uses_public_argument_names(client):

    definitions = client.get("/tools").json()

    progress = next(
        tool for tool in definitions
        if tool["name"] == "get_progress"
    )

    properties = progress["parameters"]["properties"]

    assert "from" in properties
    assert "to" in properties
    assert "from_date" not in properties
    assert "to_date" not in properties


def test_frozen_clock():

    assert store.now.isoformat() == (
        "2026-12-21T10:00:00+05:30"
    )

def test_whitespace_only_student_id(call):

    result = call(
        "get_roadmap", "ST001", "teen",
        student_id="   "
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"


def test_case_insensitive_student_id(call):

    result = call(
        "get_roadmap", "ST001", "teen",
        student_id="  st001  "
    )

    assert result["ok"] is True


def test_meaningless_faq_query(call):

    result = call(
        "search_faqs", "ST001", "teen",
        query="How do I?"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "needs_clarification"


def test_paused_student_reschedule(call):

    # Simulate an active student pausing their programme.
    store.students["ST001"]["status"] = "paused"

    before = store.sessions["S001"]["start"]

    result = call(
        "reschedule_session",
        "ST001",
        "teen",
        session_id="S001",
        new_datetime="2027-02-15T17:00:00+05:30"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "forbidden"

    # Verify no side effects.
    assert store.actions == []
    assert store.sessions["S001"]["start"] == before


def test_feedback_ids_are_unique(call):

    ids = set()

    for i in range(5):

        result = call(
            "log_feedback", "ST001", "teen",
            student_id="ST001",
            text=f"Feedback number {i}"
        )

        assert result["ok"] is True

        ids.add(
            result["data"]["feedback"]["feedback_id"]
        )

    assert len(ids) == 5
    assert len(store.actions) == 5