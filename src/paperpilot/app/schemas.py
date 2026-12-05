"""Data models shared by the API, the session store and the web interface.

`AnswerRecord` mirrors the shared answer format in the team guide (section 5).
Part 1 produces it, Part 2 displays it, Part 3 scores it. Changing it needs a
pull request that updates docs/interfaces.md and agreement from all three members.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

AnswerType = Literal["extractive", "abstractive", "yes_no", "unanswerable"]
Status = Literal["supported", "inferred", "not_in_paper"]


class Evidence(BaseModel):
    section: str
    paragraph_id: str
    sentence_ids: list[int] = Field(default_factory=list)
    quote: str = Field(min_length=1)


class AnswerRecord(BaseModel):
    question_id: str
    doc_id: str
    answer: str
    answer_type: AnswerType
    status: Status
    evidence: list[Evidence] = Field(default_factory=list)
    # Optional extras: clarifying questions offered when status is not_in_paper.
    clarifications: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _status_matches_evidence(self) -> "AnswerRecord":
        # A supported or inferred answer without evidence would be shown to the
        # user as checked when it is not. Reject it instead (requirement N4).
        if self.status in ("supported", "inferred") and not self.evidence:
            raise ValueError(f"status '{self.status}' requires at least one evidence item")
        return self


class PaperSummary(BaseModel):
    doc_id: str
    title: str
    num_sections: int


class Section(BaseModel):
    name: str
    paragraphs: list[Paragraph]


class Paragraph(BaseModel):
    paragraph_id: str
    sentences: list[str]


Section.model_rebuild()


class Paper(BaseModel):
    doc_id: str
    title: str
    abstract: str
    sections: list[Section]


class Turn(BaseModel):
    question: str
    asked_at: datetime
    answer: AnswerRecord
    # Which answer module produced this turn ("mock" or "core"), so a replayed
    # session shows where each answer came from even if the backend changed (N3).
    backend: str = "unknown"


class Session(BaseModel):
    session_id: str
    doc_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    backend: str
    turns: list[Turn] = Field(default_factory=list)


# ---- Request bodies ----


class CreateSessionRequest(BaseModel):
    doc_id: str = Field(min_length=1, max_length=200)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _not_blank(self) -> "AskRequest":
        if not self.question.strip():
            raise ValueError("question must not be blank")
        self.question = self.question.strip()
        return self


class ErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool
