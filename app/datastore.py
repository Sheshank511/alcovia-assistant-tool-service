import json
from copy import deepcopy
from pathlib import Path
from datetime import datetime
from threading import RLock
from zoneinfo import ZoneInfo


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ACTION_LOG = BASE_DIR / "actions_log.jsonl"


def normalize_id(value: str) -> str:
    return value.strip().upper()


def normalize_name(value: str) -> str:
    return " ".join(value.split()).casefold()


def parse_date(value: str):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue

    raise ValueError(f"Unsupported date format: {value}")


def parse_datetime(value: str) -> datetime:
    result = datetime.fromisoformat(value)

    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Datetime must include a timezone")

    return result


class DataStore:

    def __init__(self):
        self.lock = RLock()

        self._original = {
            name: self._load(name)
            for name in (
                "students",
                "parents",
                "coaches",
                "roadmaps",
                "sessions",
                "progress_logs",
                "faqs",
                "meta"
            )
        }

        self.reset(clear_log=True)

    @staticmethod
    def _load(name):
        with (DATA_DIR / f"{name}.json").open(
            encoding="utf-8"
        ) as file:
            return json.load(file)

    def reset(self, clear_log=True):
        with self.lock:
            data = deepcopy(self._original)

            self.meta = data["meta"]
            self.now = parse_datetime(self.meta["now"])
            self.timezone = ZoneInfo(self.meta["timezone"])

            self.students = {
                normalize_id(s["student_id"]): s
                for s in data["students"]
            }

            self.parents = {
                normalize_id(p["parent_id"]): p
                for p in data["parents"]
            }

            self.coaches = {
                normalize_id(c["coach_id"]): c
                for c in data["coaches"]
            }

            self.roadmaps = {
                normalize_id(r["student_id"]): r
                for r in data["roadmaps"]
            }

            self.sessions = {}

            for session in data["sessions"]:
                session_id = normalize_id(
                    session["session_id"]
                )

                if session_id in self.sessions:
                    if self.sessions[session_id] != session:
                        raise ValueError(
                            f"Conflicting duplicate: {session_id}"
                        )
                    continue

                self.sessions[session_id] = session

            self.progress_logs = data["progress_logs"]

            for entry in self.progress_logs:
                entry["student_id"] = normalize_id(
                    entry["student_id"]
                )

                entry["date"] = parse_date(
                    entry["date"]
                ).isoformat()

            self.faqs = data["faqs"]
            self.actions = []

            if clear_log:
                ACTION_LOG.write_text("", encoding="utf-8")

    def append_action(self, action):
        with self.lock:
            record = {
                **action,
                "timestamp": self.now.isoformat()
            }

            with ACTION_LOG.open(
                "a", encoding="utf-8"
            ) as file:
                file.write(json.dumps(record) + "\n")

            self.actions.append(deepcopy(record))


store = DataStore()