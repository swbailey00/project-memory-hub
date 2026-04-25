from __future__ import annotations

from dataclasses import dataclass, field

from .common import JsonModel, compact_timestamp, utc_now_iso


@dataclass(slots=True)
class OpenQuestion(JsonModel):
    id: str = field(default_factory=lambda: f"q_{compact_timestamp()}")
    question: str = ""
    context: str = ""
    status: str = "open"
    created_at: str = field(default_factory=utc_now_iso)
    tags: list[str] = field(default_factory=list)

