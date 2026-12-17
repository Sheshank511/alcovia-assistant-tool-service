from app.datastore import store, normalize_id
from app.errors import ToolError


def authenticate(caller_id: str, role: str):

    if role not in ("teen", "parent", "coach"):
        raise ToolError(
            "invalid_request",
            "Role must be teen, parent or coach."
        )

    caller_id = normalize_id(caller_id)

    collections = {
        "teen": store.students,
        "parent": store.parents,
        "coach": store.coaches
    }

    caller = collections[role].get(caller_id)

    if caller is None:
        raise ToolError(
            "forbidden",
            "Caller identity does not match the supplied role."
        )

    return caller


def allowed_student_ids(caller_id: str, role: str):

    caller = authenticate(caller_id, role)
    caller_id = normalize_id(caller_id)

    if role == "teen":
        return {caller_id}

    linked_ids = {
        normalize_id(student_id)
        for student_id in caller["student_ids"]
    }

    allowed = set()

    for student_id in linked_ids:
        student = store.students.get(student_id)

        if student is None:
            continue

        if role == "parent":
            parent_ids = {
                normalize_id(parent_id)
                for parent_id in student["parent_ids"]
            }

            if caller_id in parent_ids:
                allowed.add(student_id)

        elif role == "coach":
            if normalize_id(student["coach_id"]) == caller_id:
                allowed.add(student_id)

    return allowed


def require_student_access(
    caller_id: str,
    role: str,
    student_id: str
):
    allowed = allowed_student_ids(caller_id, role)
    student_id = normalize_id(student_id)

    if student_id not in allowed:
        raise ToolError(
            "forbidden",
            "You are not authorized to access this student."
        )

    return store.students[student_id]


def require_session_access(
    caller_id: str,
    role: str,
    session_id: str
):
    allowed = allowed_student_ids(caller_id, role)
    session_id = normalize_id(session_id)

    session = store.sessions.get(session_id)

    if (
        session is None
        or normalize_id(session["student_id"]) not in allowed
    ):
        raise ToolError(
            "not_found",
            "Session not found among your accessible sessions."
        )

    return session