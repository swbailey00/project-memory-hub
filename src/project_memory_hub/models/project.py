from __future__ import annotations

from dataclasses import dataclass, field

from .common import JsonModel, utc_now_iso


@dataclass(slots=True)
class Project(JsonModel):
    slug: str
    name: str
    description: str = ""
    status: str = "active"
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

