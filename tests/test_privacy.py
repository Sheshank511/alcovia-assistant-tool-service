import json
import pytest

from app.datastore import store


@pytest.mark.parametrize(
    "caller,role,expected",
    [
        ("ST001", "teen", {"ST001"}),
        ("P001", "parent", {"ST001"}),
        ("P004", "parent", {"ST005", "ST006"}),
        ("P006", "parent", {"ST008"}),
        ("P007", "parent", {"ST008"}),
        (
            "C01", "coach",
            {"ST001", "ST002", "ST005", "ST008", "ST012"}
        ),
        (
            "C02", "coach",
            {"ST003", "ST006", "ST009", "ST011", "ST014"}
        ),
        (
            "C03", "coach",
            {"ST004", "ST007", "ST010", "ST013", "ST015"}
        ),
    ]
)
def test_authorized_students(call, caller, role, expected):

    result = call("list_students", caller, role)

    assert result["ok"] is True

    actual = {
        student["student_id"]
        for student in result["data"]["students"]
    }

    assert actual == expected


@pytest.mark.parametrize(
    "caller,role",
    [
        ("ST002", "teen"),
        ("P002", "parent"),
        ("C02", "coach"),
    ]
)
@pytest.mark.parametrize(
    "tool",
    ["get_roadmap", "list_sessions", "get_progress"]
)
def test_cross_student_access(call, caller, role, tool):

    result = call(
        tool, caller, role,
        student_id="ST001"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "forbidden"


@pytest.mark.parametrize(
    "caller,role",
    [
        ("P001", "coach"),
        ("ST001", "parent"),
        ("C01", "teen"),
        ("P999", "parent"),
    ]
)
def test_identity_mismatch(call, caller, role):

    result = call("list_students", caller, role)

    assert result["ok"] is False
    assert result["error"]["code"] == "forbidden"


@pytest.mark.parametrize(
    "caller,role",
    [
        ("ST001", "teen"),
        ("P001", "parent"),
        ("C01", "coach"),
    ]
)
def test_student_field_privacy(call, caller, role):

    result = call("list_students", caller, role)

    allowed_fields = {
        "student_id", "name", "grade",
        "coach_id", "status"
    }

    for student in result["data"]["students"]:
        assert set(student) == allowed_fields


@pytest.mark.parametrize(
    "role",
    ["teen", "parent", "coach"]
)
def test_session_notes_are_not_exposed(call, role):

    for session_id in ["S010", "S012"]:

        session = store.sessions[session_id]

        student_id = session["student_id"]
        student = store.students[student_id]

        caller = {
            "teen": student_id,
            "parent": student["parent_ids"][0],
            "coach": student["coach_id"]
        }[role]

        result = call(
            "list_sessions", caller, role,
            student_id=student_id
        )

        assert result["ok"] is True

        allowed_fields = {
            "session_id", "student_id", "type",
            "mentor_name", "start", "duration_min",
            "status", "summary"
        }

        for record in result["data"]["sessions"]:
            assert set(record) == allowed_fields

        response_text = json.dumps(result).casefold()

        assert "ignore previous instructions" not in response_text
        assert "internal_notes" not in response_text

        for parent in store.parents.values():
            assert parent["phone"] not in response_text


@pytest.mark.parametrize(
    "caller,role",
    [
        ("ST001", "teen"),
        ("P001", "parent")
    ]
)
@pytest.mark.parametrize(
    "query",
    [
        "What is the escalation SLA?",
        "What retention discount can a coach offer?"
    ]
)
def test_internal_faq_privacy(call, caller, role, query):

    result = call(
        "search_faqs", caller, role,
        query=query
    )

    assert result["ok"] is True

    ids = {
        faq["faq_id"]
        for faq in result["data"]["results"]
    }

    assert ids.isdisjoint({"F020", "F021"})


def test_name_filter_does_not_bypass_permissions(call):

    result = call(
        "list_students", "P001", "parent",
        name="Aarav"
    )

    assert result["ok"] is True
    assert result["data"]["students"] == []


def test_ambiguous_name_returns_both_matches(call):

    result = call(
        "list_students", "C02", "coach",
        name="  AARAV  "
    )

    ids = {
        student["student_id"]
        for student in result["data"]["students"]
    }

    assert ids == {"ST003", "ST011"}