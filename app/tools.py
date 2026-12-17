import re
from copy import deepcopy
from datetime import date, datetime, timedelta

from app.datastore import (
    store,
    normalize_id,
    normalize_name,
    parse_date,
    parse_datetime
)

from app.auth import (
    authenticate,
    allowed_student_ids,
    require_student_access,
    require_session_access
)

from app.errors import ToolError


def select_fields(record, fields):
    return {
        field: record[field]
        for field in fields
    }


def serialize_student(student):
    return select_fields(
        student,
        (
            "student_id",
            "name",
            "grade",
            "coach_id",
            "status"
        )
    )


def serialize_session(session):
    result = select_fields(
        session,
        (
            "session_id",
            "student_id",
            "type",
            "mentor_name",
            "start",
            "duration_min",
            "status"
        )
    )

    result["summary"] = (
        session.get("summary_for_family") or None
    )

    return result


def serialize_progress(entry):
    return select_fields(
        entry,
        (
            "log_id",
            "student_id",
            "date",
            "text"
        )
    )


def serialize_faq(faq):
    return select_fields(
        faq,
        (
            "faq_id",
            "question",
            "answer",
            "updated_at"
        )
    )
def list_students(caller_id, role, args):

    allowed = allowed_student_ids(caller_id, role)

    students = [
        student
        for student_id, student in store.students.items()
        if student_id in allowed
    ]

    if args.name is not None:
        query = normalize_name(args.name)

        students = [
            student
            for student in students
            if query in normalize_name(student["name"])
        ]

    students.sort(key=lambda s: s["student_id"])

    return {
        "students": [
            serialize_student(student)
            for student in students
        ]
    }

def get_roadmap(caller_id, role, args):

    student = require_student_access(
        caller_id,
        role,
        args.student_id
    )

    student_id = normalize_id(student["student_id"])

    roadmap = store.roadmaps.get(student_id)

    if roadmap is None:
        raise ToolError(
            "not_found",
            "No roadmap is available for this student."
        )

    return deepcopy(roadmap)
def list_sessions(caller_id, role, args):

    student = require_student_access(
        caller_id,
        role,
        args.student_id
    )

    student_id = normalize_id(student["student_id"])

    sessions = []

    for session in store.sessions.values():

        if normalize_id(session["student_id"]) != student_id:
            continue

        start = parse_datetime(session["start"])

        if args.status == "upcoming":

            if (
                start < store.now
                or session["status"] != "scheduled"
            ):
                continue

        elif args.status == "past":

            if start >= store.now:
                continue

        sessions.append(session)

    sessions.sort(
        key=lambda session: (
            parse_datetime(session["start"]),
            session["session_id"]
        )
    )

    return {
        "sessions": [
            serialize_session(session)
            for session in sessions
        ]
    }

def get_progress(caller_id, role, args):

    student = require_student_access(
        caller_id,
        role,
        args.student_id
    )

    student_id = normalize_id(student["student_id"])

    try:
        from_date = (
            date.fromisoformat(args.from_date)
            if args.from_date is not None
            else date.min
        )

        to_date = (
            date.fromisoformat(args.to_date)
            if args.to_date is not None
            else date.max
        )

    except ValueError:
        raise ToolError(
            "invalid_request",
            "Dates must use YYYY-MM-DD format."
        )

    if from_date > to_date:
        raise ToolError(
            "invalid_request",
            "'from' must not be later than 'to'."
        )

    entries = []

    for entry in store.progress_logs:

        if normalize_id(entry["student_id"]) != student_id:
            continue

        entry_date = parse_date(entry["date"])

        if from_date <= entry_date <= to_date:
            entries.append(entry)

    entries.sort(
        key=lambda entry: (
            parse_date(entry["date"]),
            entry["log_id"]
        )
    )

    return {
        "entries": [
            serialize_progress(entry)
            for entry in entries
        ]
    }

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was",
    "were", "i", "my", "me", "we", "our",
    "you", "your", "it", "its", "do", "does",
    "can", "could", "would", "should", "how",
    "what", "when", "where", "which", "who",
    "of", "to", "for", "in", "on", "at",
    "and", "or", "with", "be", "there",
    "get", "about", "please", "tell"
}


SYNONYMS = {
    "refunds": "refund",
    "sessions": "session",
    "mentors": "mentor",
    "coaches": "coach",
    "students": "student",
    "parents": "parent",
    "workshops": "workshop",
    "payments": "payment",
    "applications": "application",
    "universities": "university",
    "rescheduling": "reschedule",
    "rescheduled": "reschedule",
    "postpone": "reschedule",
    "rebook": "reschedule",
    "duration": "long",
    "cost": "fee",
    "fees": "fee",
    "holiday": "break",
    "holidays": "break",
    "pause": "paused",
    "reports": "report",
    "program": "programme",
    "certificates": "certificate"
}


def tokenize(text):

    words = re.findall(
        r"[a-z0-9]+",
        text.casefold()
    )

    return {
        SYNONYMS.get(word, word)
        for word in words
        if word not in STOP_WORDS
    }


def latest_visible_faqs(role):

    latest = {}

    for faq in store.faqs:

        audience = faq.get("audience")

        if audience != "all":
            if not (
                audience == "internal"
                and role == "coach"
            ):
                continue

        key = (
            normalize_name(faq["question"]),
            audience
        )

        existing = latest.get(key)

        if (
            existing is None
            or parse_date(faq["updated_at"])
            > parse_date(existing["updated_at"])
        ):
            latest[key] = faq

    return list(latest.values())


def search_faqs(caller_id, role, args):

    authenticate(caller_id, role)

    query_tokens = tokenize(args.query)

    if not query_tokens:
        raise ToolError(
            "needs_clarification",
            "Please provide a more specific FAQ question."
        )

    faqs = latest_visible_faqs(role)

    # Stage 1: Exact normalized question matching
    exact_matches = [
        faq for faq in faqs
        if tokenize(faq["question"]) == query_tokens
    ]

    if exact_matches:
        exact_matches.sort(
            key=lambda faq: parse_date(faq["updated_at"]),
            reverse=True
        )

        return {
            "results": [
                serialize_faq(faq)
                for faq in exact_matches
            ]
        }

    # Stage 2: Keyword-based retrieval
    ranked = []

    for faq in faqs:

        question_tokens = tokenize(faq["question"])
        answer_tokens = tokenize(faq["answer"])

        question_matches = len(
            query_tokens & question_tokens
        )

        answer_matches = len(
            query_tokens & answer_tokens
        )

        matched_tokens = query_tokens & (
            question_tokens | answer_tokens
        )

        coverage = len(matched_tokens) / len(query_tokens)

        if coverage < 0.75:
            continue

        if question_matches == 0 and answer_matches < 2:
            continue

        score = 3 * question_matches + answer_matches

        ranked.append((score, faq))

    ranked.sort(
        key=lambda item: (
            item[0],
            parse_date(item[1]["updated_at"])
        ),
        reverse=True
    )

    if not ranked:
        return {"results": []}

    best_score = ranked[0][0]

    return {
        "results": [
            serialize_faq(faq)
            for score, faq in ranked[:5]
            if score >= 0.8 * best_score
        ]
    }

MIN_NOTICE_HOURS = 12
MAX_MONTHLY_RESCHEDULES = 3


def intervals_overlap(start1, end1, start2, end2):
    return start1 < end2 and start2 < end1


def overlaps_winter_break(start, end):

    start = start.astimezone(store.timezone)
    end = end.astimezone(store.timezone)

    for year in range(start.year - 1, end.year + 1):

        break_start = datetime(
            year, 12, 30,
            tzinfo=store.timezone
        )

        break_end = datetime(
            year + 1, 1, 4,
            tzinfo=store.timezone
        )

        if intervals_overlap(
            start, end,
            break_start, break_end
        ):
            return True

    return False


def monthly_reschedule_count(student_id):

    now = store.now.astimezone(store.timezone)

    count = 0

    for action in store.actions:

        if action.get("tool") != "reschedule_session":
            continue

        if action.get("student_id") != student_id:
            continue

        timestamp = parse_datetime(
            action["timestamp"]
        ).astimezone(store.timezone)

        if (
            timestamp.year == now.year
            and timestamp.month == now.month
        ):
            count += 1

    return count


def check_session_conflicts(session, new_start):

    new_end = new_start + timedelta(
        minutes=session["duration_min"]
    )

    for other in store.sessions.values():

        if other["session_id"] == session["session_id"]:
            continue

        if other["status"] != "scheduled":
            continue

        other_start = parse_datetime(other["start"])

        if other_start < store.now:
            continue

        same_student = (
            normalize_id(other["student_id"])
            == normalize_id(session["student_id"])
        )

        same_mentor = (
            other["mentor_id"] == session["mentor_id"]
        )

        if not (same_student or same_mentor):
            continue

        other_end = other_start + timedelta(
            minutes=other["duration_min"]
        )

        if intervals_overlap(
            new_start, new_end,
            other_start, other_end
        ):
            raise ToolError(
                "invalid_request",
                "The requested time conflicts with "
                "an existing session. Choose another time."
            )

def reschedule_session(caller_id, role, args):

    with store.lock:

        # 1. Authenticate and authorize
        session = require_session_access(
            caller_id,
            role,
            args.session_id
        )

        student_id = normalize_id(
            session["student_id"]
        )

        student = store.students[student_id]

        # 2. Check programme status
        if student["status"] != "active":
            raise ToolError(
                "forbidden",
                "Sessions cannot be rescheduled "
                "while the programme is inactive."
            )

        # 3. Check session status
        if session["status"] != "scheduled":
            raise ToolError(
                "invalid_request",
                "Only scheduled sessions can be rescheduled."
            )

        old_start = parse_datetime(session["start"])

        if old_start <= store.now:
            raise ToolError(
                "invalid_request",
                "Past sessions cannot be rescheduled."
            )

        # 4. Enforce notice period
        if old_start - store.now < timedelta(
            hours=MIN_NOTICE_HOURS
        ):
            raise ToolError(
                "invalid_request",
                "Rescheduling requires at least "
                "12 hours' notice."
            )

        # 5. Validate requested datetime
        try:
            new_start = parse_datetime(
                args.new_datetime
            )
        except (ValueError, TypeError):
            raise ToolError(
                "invalid_request",
                "Provide an ISO 8601 datetime "
                "with a timezone."
            )

        if new_start <= store.now:
            raise ToolError(
                "invalid_request",
                "The new session time must be "
                "in the future."
            )

        if new_start == old_start:
            raise ToolError(
                "invalid_request",
                "The requested time is the same "
                "as the current session time."
            )

        new_end = new_start + timedelta(
            minutes=session["duration_min"]
        )

        # 6. Enforce winter break
        if overlaps_winter_break(new_start, new_end):
            raise ToolError(
                "invalid_request",
                "Sessions cannot take place during "
                "the winter break from December 30 "
                "to January 3."
            )

        # 7. Check monthly limit
        if monthly_reschedule_count(student_id) >= (
            MAX_MONTHLY_RESCHEDULES
        ):
            raise ToolError(
                "invalid_request",
                "The student has reached the monthly "
                "limit of three reschedules."
            )

        # 8. Check scheduling conflicts
        check_session_conflicts(
            session,
            new_start
        )

        # 9. Prepare updated session
        updated_session = deepcopy(session)

        updated_session["start"] = (
            new_start.astimezone(
                store.timezone
            ).isoformat()
        )

        # 10. Record successful action
        store.append_action({
            "tool": "reschedule_session",
            "caller_id": normalize_id(caller_id),
            "role": role,
            "student_id": student_id,
            "session_id": session["session_id"],
            "old_datetime": session["start"],
            "new_datetime": updated_session["start"]
        })

        # 11. Commit state change
        store.sessions[
            session["session_id"]
        ] = updated_session

        return {
            "session": serialize_session(
                updated_session
            )
        }

def escalate_to_coach(caller_id, role, args):

    with store.lock:

        student = require_student_access(
            caller_id,
            role,
            args.student_id
        )

        student_id = normalize_id(
            student["student_id"]
        )

        coach_id = normalize_id(
            student["coach_id"]
        )

        if coach_id not in store.coaches:
            raise ToolError(
                "not_found",
                "No assigned coach is available."
            )

        reason = args.reason.strip()
        summary = args.summary.strip()

        if not reason or not summary:
            raise ToolError(
                "invalid_request",
                "Both reason and summary are required."
            )

        task_count = sum(
            1
            for action in store.actions
            if action.get("tool") == "escalate_to_coach"
        )

        task_id = f"T-{task_count + 1:04d}"

        task = {
            "task_id": task_id,
            "student_id": student_id,
            "coach_id": coach_id,
            "reason": reason
        }

        store.append_action({
            "tool": "escalate_to_coach",
            "caller_id": normalize_id(caller_id),
            "role": role,
            **task,
            "summary": summary
        })

        return {"task": task}

def log_feedback(caller_id, role, args):

    with store.lock:

        student = require_student_access(
            caller_id,
            role,
            args.student_id
        )

        student_id = normalize_id(
            student["student_id"]
        )

        text = args.text.strip()

        if not text:
            raise ToolError(
                "invalid_request",
                "Feedback text cannot be empty."
            )

        feedback_count = sum(
            1
            for action in store.actions
            if action.get("tool") == "log_feedback"
        )

        feedback_id = f"FB-{feedback_count + 1:04d}"

        feedback = {
            "feedback_id": feedback_id,
            "student_id": student_id
        }

        store.append_action({
            "tool": "log_feedback",
            "caller_id": normalize_id(caller_id),
            "role": role,
            **feedback,
            "text": text
        })

        return {"feedback": feedback}