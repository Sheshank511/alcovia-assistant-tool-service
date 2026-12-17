import json
import pytest

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor

from app import datastore
from app.datastore import store
from app.tools import intervals_overlap
from datetime import datetime


def test_reschedule_persists(call):

    result = call(
        "reschedule_session", "P014", "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30"
    )

    assert result["ok"] is True

    sessions = call(
        "list_sessions", "ST014", "teen",
        student_id="ST014"
    )

    updated = next(
        session
        for session in sessions["data"]["sessions"]
        if session["session_id"] == "S005"
    )

    assert updated["start"] == (
        "2026-12-28T17:30:00+05:30"
    )

    assert len(store.actions) == 1


@pytest.mark.parametrize(
    "new_datetime",
    [
        "2026-12-20T17:00:00+05:30",
        "2026-12-31T17:00:00+05:30",
        "2027-01-03T17:00:00+05:30",
        "2026-12-26T16:00:00+05:30",
        "2026-12-22T18:00:00+05:30",
        "2026-12-28T17:00:00",
        "tomorrow evening",
        "not-a-date"
    ]
)
def test_rejected_reschedule_is_atomic(call, new_datetime):

    before = deepcopy(store.sessions)
    before_log = datastore.ACTION_LOG.read_text()

    result = call(
        "reschedule_session", "ST001", "teen",
        session_id="S001",
        new_datetime=new_datetime
    )

    assert result["ok"] is False
    assert store.sessions == before
    assert store.actions == []
    assert datastore.ACTION_LOG.read_text() == before_log


def test_insufficient_notice(call):

    result = call(
        "reschedule_session", "ST007", "teen",
        session_id="S007",
        new_datetime="2026-12-28T17:00:00+05:30"
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"
    assert store.actions == []


def test_cancelled_session_rejected(call):

    student_id = store.sessions["S009"]["student_id"]

    result = call(
        "reschedule_session", student_id, "teen",
        session_id="S009",
        new_datetime="2026-12-28T17:00:00+05:30"
    )

    assert result["ok"] is False
    assert store.actions == []


def test_monthly_limit_shared_between_callers(call):

    for caller, role, new_time in [
        (
            "ST001", "teen",
            "2027-02-10T09:00:00+05:30"
        ),
        (
            "P001", "parent",
            "2027-02-11T09:00:00+05:30"
        ),
        (
            "C01", "coach",
            "2027-02-12T09:00:00+05:30"
        )
    ]:

        result = call(
            "reschedule_session", caller, role,
            session_id="S001",
            new_datetime=new_time
        )

        assert result["ok"] is True

    before = deepcopy(store.sessions)

    result = call(
        "reschedule_session", "ST001", "teen",
        session_id="S001",
        new_datetime="2027-02-13T09:00:00+05:30"
    )

    assert result["ok"] is False
    assert len(store.actions) == 3
    assert store.sessions == before


def test_unauthorized_action_has_no_side_effects(call):

    before = deepcopy(store.sessions)

    result = call(
        "reschedule_session", "P002", "parent",
        session_id="S001",
        new_datetime="2026-12-28T17:00:00+05:30"
    )

    assert result["ok"] is False
    assert store.sessions == before
    assert store.actions == []


def test_escalation_routes_to_assigned_coach(call):

    result = call(
        "escalate_to_coach", "P009", "parent",
        student_id="ST009",
        reason="mentor_change",
        summary="Request a different mentor."
    )

    assert result["ok"] is True
    assert result["data"]["task"]["coach_id"] == "C02"
    assert store.actions[0]["summary"] == (
        "Request a different mentor."
    )


def test_feedback_is_recorded(call):

    text = "The workshop was too fast."

    result = call(
        "log_feedback", "ST010", "teen",
        student_id="ST010",
        text=text
    )

    assert result["ok"] is True

    records = [
        json.loads(line)
        for line in datastore.ACTION_LOG.read_text().splitlines()
    ]

    assert len(records) == 1
    assert records[0]["text"] == text
    assert records[0]["timestamp"] == store.now.isoformat()


@pytest.mark.parametrize(
    "tool,args",
    [
        (
            "log_feedback",
            {"text": "Unauthorized feedback"}
        ),
        (
            "escalate_to_coach",
            {"reason": "help", "summary": "Unauthorized"}
        )
    ]
)
def test_unauthorized_student_actions(call, tool, args):

    result = call(
        tool, "P002", "parent",
        student_id="ST001",
        **args
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "forbidden"
    assert store.actions == []


def test_unique_feedback_ids_under_concurrency(call):

    def submit(index):

        return call(
            "log_feedback", "ST001", "teen",
            student_id="ST001",
            text=f"Feedback {index}"
        )

    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(submit, range(10)))

    assert all(result["ok"] for result in results)

    ids = {
        result["data"]["feedback"]["feedback_id"]
        for result in results
    }

    assert len(ids) == 10
    assert len(store.actions) == 10


def test_adjacent_intervals_do_not_overlap():

    start1 = datetime.fromisoformat("2026-12-28T17:00:00")
    end1 = datetime.fromisoformat("2026-12-28T17:45:00")

    start2 = datetime.fromisoformat("2026-12-28T17:45:00")
    end2 = datetime.fromisoformat("2026-12-28T18:30:00")

    assert not intervals_overlap(
        start1, end1, start2, end2
    )


def test_reset_restores_sessions_and_log(client, call):

    original = deepcopy(store.sessions)

    result = call(
        "reschedule_session", "P014", "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30"
    )

    assert result["ok"] is True
    assert store.sessions != original

    response = client.post("/reset")

    assert response.json()["ok"] is True
    assert store.sessions == original
    assert store.actions == []
    assert datastore.ACTION_LOG.read_text() == ""