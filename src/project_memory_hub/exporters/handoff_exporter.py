from __future__ import annotations

from pathlib import Path

from project_memory_hub.core import HandoffService


class HandoffExporter:
    def __init__(self, root: Path) -> None:
        self.service = HandoffService(root)

    def generate(self, slug: str) -> tuple[Path, Path]:
        return self.service.generate(slug)

