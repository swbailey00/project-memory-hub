from __future__ import annotations

from dataclasses import dataclass, field

from .common import JsonModel, utc_now_iso


@dataclass(slots=True)
class Handoff(JsonModel):
    project_slug: str
    generated_at: str = field(default_factory=utc_now_iso)
    summary: str = "Current project context packet."
    included_source_ids: list[str] = field(default_factory=list)
    decision_count: int = 0
    open_question_count: int = 0
    notes_path: str = ""

