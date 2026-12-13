"""assistant API schemas."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    project_id: uuid.UUID | None = None
    history: list[HistoryItem] = Field(default_factory=list[HistoryItem], max_length=12)


class ToolLink(BaseModel):
    name: str
    web_path: str


class UsageOut(BaseModel):
    enabled: bool
    available: bool  # a provider is configured on the server
    day: str
    user_questions: int
    user_limit: int
    org_questions: int
    org_limit: int
    input_tokens: int
    output_tokens: int


class ChatOut(BaseModel):
    answer: str
    tools: list[ToolLink]
    unverified: list[str]  # numbers not found in any tool output (shown as a warning)
    truncated: list[str]
    stopped: bool
    usage: UsageOut


class ReportIn(BaseModel):
    project_id: uuid.UUID
    period_from: date
    period_to: date
    summary: bool = False  # add the model's short overview (counts as one question)


class ReportSectionOut(BaseModel):
    key: str
    title: str
    lines: list[str]
    web_path: str


class ReportOut(BaseModel):
    title: str
    period_from: date
    period_to: date
    sections: list[ReportSectionOut]
    summary: str | None
    unverified: list[str]
