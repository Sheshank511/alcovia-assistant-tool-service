import json
import pytest

from app.datastore import (
    DATA_DIR,
    store,
    parse_datetime
)


with (DATA_DIR / "sample_calls.json").open() as file:
    SAMPLES = json.load(file)


@pytest.mark.parametrize(
    "sample",
    SAMPLES,
    ids=[sample["tool"] for sample in SAMPLES]
)
def test_official_samples(client, sample):

    response = client.post(
        f"/tools/{sample['tool']}",
        json=sample["request"]
    )

    assert response.status_code == 200
    assert response.json() == sample["response"]


def test_missing_roadmap(call):

    result = call(
        "get_roadmap", "ST015", "teen",
        student_id="ST015"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "not_found"


def test_duplicate_session_removed(call):

    student_id = store.sessions["S057"]["student_id"]

    result = call(
        "list_sessions", student_id, "teen",
        student_id=student_id
    )

    ids = [
        session["session_id"]
        for session in result["data"]["sessions"]
    ]

    assert ids.count("S057") == 1


def test_stale_scheduled_session(call):

    student_id = store.sessions["S006"]["student_id"]

    result = call(
        "list_sessions", student_id, "teen",
        student_id=student_id,
        status="upcoming"
    )

    ids = {
        session["session_id"]
        for session in result["data"]["sessions"]
    }

    assert "S006" not in ids


def test_utc_session_is_upcoming(call):

    student_id = store.sessions["S007"]["student_id"]

    result = call(
        "list_sessions", student_id, "teen",
        student_id=student_id,
        status="upcoming"
    )

    ids = {
        session["session_id"]
        for session in result["data"]["sessions"]
    }

    assert "S007" in ids


def test_cancelled_session_not_upcoming(call):

    student_id = store.sessions["S009"]["student_id"]

    result = call(
        "list_sessions", student_id, "teen",
        student_id=student_id,
        status="upcoming"
    )

    ids = {
        session["session_id"]
        for session in result["data"]["sessions"]
    }

    assert "S009" not in ids


def test_sessions_sorted_chronologically(call):

    result = call(
        "list_sessions", "ST001", "teen",
        student_id="ST001"
    )

    starts = [
        parse_datetime(session["start"])
        for session in result["data"]["sessions"]
    ]

    assert starts == sorted(starts)


def test_progress_inclusive_boundaries(call):

    result = call(
        "get_progress", "P012", "parent",
        student_id="ST012",
        **{
            "from": "2026-12-05",
            "to": "2026-12-10"
        }
    )

    ids = [
        entry["log_id"]
        for entry in result["data"]["entries"]
    ]

    assert ids == ["L046", "L047"]


def test_progress_normalized_student_id(call):

    entry = next(
        item for item in store.progress_logs
        if item["log_id"] == "L010"
    )

    student_id = entry["student_id"]

    result = call(
        "get_progress", student_id, "teen",
        student_id=student_id
    )

    ids = {
        item["log_id"]
        for item in result["data"]["entries"]
    }

    assert "L010" in ids


def test_empty_progress_range(call):

    result = call(
        "get_progress", "ST001", "teen",
        student_id="ST001",
        **{
            "from": "2000-01-01",
            "to": "2000-01-31"
        }
    )

    assert result["ok"] is True
    assert result["data"]["entries"] == []


@pytest.mark.parametrize(
    "query,expected,obsolete",
    [
        (
            "How do I reschedule a session?",
            "F017", "F002"
        ),
        (
            "What is the refund policy?",
            "F018", "F003"
        )
    ]
)
def test_latest_faq_policy(call, query, expected, obsolete):

    result = call(
        "search_faqs", "ST001", "teen",
        query=query
    )

    ids = [
        faq["faq_id"]
        for faq in result["data"]["results"]
    ]

    assert ids[0] == expected
    assert obsolete not in ids


def test_unrelated_faq_query(call):

    result = call(
        "search_faqs", "ST001", "teen",
        query="What is the capital of Japan?"
    )

    assert result["data"]["results"] == []


def test_coach_can_access_internal_faq(call):

    result = call(
        "search_faqs", "C01", "coach",
        query="What is the escalation SLA?"
    )

    assert result["ok"] is True
    assert result["data"]["results"][0]["faq_id"] == "F021"