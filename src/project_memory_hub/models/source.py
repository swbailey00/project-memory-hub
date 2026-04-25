from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .common import JsonModel, utc_now_iso


@dataclass(slots=True)
class Source(JsonModel):
    id: str
    source_type: str
    title: str
    original_path: str
    stored_raw_path: str
    normalized_path: str
    imported_at: str = field(default_factory=utc_now_iso)
    conversation_count: int | None = None
    notes: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

