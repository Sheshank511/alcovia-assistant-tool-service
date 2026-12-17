from app import schemas, tools


TOOL_REGISTRY = {
    "list_students": {
        "description": (
            "List students the authenticated caller is "
            "authorized to access. Teens can access themselves, "
            "parents their linked children, and coaches their "
            "assigned students. Optionally filter by name. "
            "Use this tool to resolve a student's identity "
            "before calling student-specific tools. "
            "If multiple students match, ask the caller "
            "which student they mean. Never guess an ID."
        ),
        "schema": schemas.ListStudentsArgs,
        "handler": tools.list_students
    },

    "get_roadmap": {
        "description": (
            "Retrieve an authorized student's roadmap, "
            "including goals, milestones, completion statuses "
            "and due dates. Requires a confirmed student_id. "
            "Use list_students if the student's identity "
            "is uncertain. A not_found error means no "
            "roadmap is available; do not invent one."
        ),
        "schema": schemas.StudentArgs,
        "handler": tools.get_roadmap
    },

    "list_sessions": {
        "description": (
            "Retrieve sessions belonging to an authorized "
            "student, sorted by start time. Use status "
            "'upcoming' for future scheduled sessions, "
            "'past' for historical sessions, or omit status "
            "to retrieve all sessions. Returns session IDs "
            "and family-visible summaries, not internal notes. "
            "Use this tool to identify a session before "
            "requesting a reschedule."
        ),
        "schema": schemas.ListSessionsArgs,
        "handler": tools.list_sessions
    },

    "get_progress": {
        "description": (
            "Retrieve an authorized student's recorded "
            "progress entries in chronological order. "
            "Optional 'from' and 'to' dates use YYYY-MM-DD "
            "format and are inclusive. Omit either date "
            "for an unbounded range. An empty list means "
            "no matching recorded entries, not necessarily "
            "that the student made no progress."
        ),
        "schema": schemas.GetProgressArgs,
        "handler": tools.get_progress
    },

    "search_faqs": {
        "description": (
            "Search current programme FAQs using a natural "
            "language query. Results are filtered by caller "
            "permissions and outdated duplicate policies "
            "are excluded. Use for general programme "
            "questions, not individual student records. "
            "If no relevant results are returned, explain "
            "that the available FAQs do not answer the "
            "question. Do not invent programme policies."
        ),
        "schema": schemas.SearchFAQsArgs,
        "handler": tools.search_faqs
    },

    "reschedule_session": {
        "description": (
            "ACTION: Move an existing scheduled session "
            "to a new datetime. Requires an authorized "
            "session_id and an ISO 8601 new_datetime "
            "with an explicit timezone offset. "
            "Only call when the user clearly requests "
            "the change and the intended session and time "
            "are unambiguous. Enforces notice periods, "
            "monthly limits, programme status, winter "
            "break restrictions and scheduling conflicts. "
            "A successful call changes the session and "
            "records an action. A rejected call makes "
            "no change. Do not retry with a different "
            "time without the caller's agreement."
        ),
        "schema": schemas.RescheduleSessionArgs,
        "handler": tools.reschedule_session
    },

    "escalate_to_coach": {
        "description": (
            "ACTION: Create a task for an authorized "
            "student's assigned coach. Provide student_id, "
            "a concise reason and an accurate summary "
            "of the issue. Use when the caller requests "
            "coach assistance or escalation. The coach "
            "is determined by trusted student records. "
            "This creates a recorded task but does not "
            "send a message or guarantee a resolution."
        ),
        "schema": schemas.EscalateToCoachArgs,
        "handler": tools.escalate_to_coach
    },

    "log_feedback": {
        "description": (
            "ACTION: Record feedback or a complaint "
            "for an authorized student. Requires student_id "
            "and non-empty feedback text. Preserve the "
            "caller's meaning without inventing details. "
            "Only call when the caller intends to submit "
            "feedback. Returns a feedback ID on success. "
            "Does not send notifications or automatically "
            "create a coach escalation."
        ),
        "schema": schemas.LogFeedbackArgs,
        "handler": tools.log_feedback
    }
}


def get_tool_definitions():

    return [
        {
            "name": name,
            "description": definition["description"],
            "parameters": definition[
                "schema"
            ].model_json_schema(by_alias=True)
        }
        for name, definition in TOOL_REGISTRY.items()
    ]