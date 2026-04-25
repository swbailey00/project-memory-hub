from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .common import JsonModel, compact_timestamp


@dataclass(slots=True)
class Decision(JsonModel):
    id: str = field(default_factory=lambda: f"dec_{compact_timestamp()}")
    summary: str = ""
    rationale: str = ""
    status: str = "accepted"
    date: str = field(default_factory=lambda: date.today().isoformat())
    tags: list[str] = field(default_factory=list)

