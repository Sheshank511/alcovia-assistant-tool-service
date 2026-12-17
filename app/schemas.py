from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True
    )


class ToolRequest(StrictModel):
    caller_id: str = Field(min_length=1)
    role: Literal["teen", "parent", "coach"]
    args: dict


class ListStudentsArgs(StrictModel):
    name: str | None = Field(default=None, min_length=1)


class StudentArgs(StrictModel):
    student_id: str = Field(min_length=1)


class ListSessionsArgs(StudentArgs):
    status: Literal["upcoming", "past"] | None = None


class GetProgressArgs(StudentArgs):
    from_date: str | None = Field(
        default=None,
        alias="from"
    )
    to_date: str | None = Field(
        default=None,
        alias="to"
    )


class SearchFAQsArgs(StrictModel):
    query: str = Field(min_length=1)


class RescheduleSessionArgs(StrictModel):
    session_id: str = Field(min_length=1)
    new_datetime: str = Field(min_length=1)


class EscalateToCoachArgs(StudentArgs):
    reason: str = Field(min_length=1)
    summary: str = Field(min_length=1)


class LogFeedbackArgs(StudentArgs):
    text: str = Field(min_length=1)