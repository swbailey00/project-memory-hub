from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class FileSystemStore:
    SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

    def __init__(self, root: Path) -> None:
        self.root = root
        self.projects_dir = root / "projects"
        self.raw_imports_dir = root / "data" / "raw" / "imports"
        self.processed_sources_dir = root / "data" / "processed" / "sources"

    def ensure_base_structure(self) -> None:
        for path in (
            self.projects_dir,
            self.raw_imports_dir,
            self.processed_sources_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def project_dir(self, slug: str) -> Path:
        self.validate_project_slug(slug)
        return self.projects_dir / slug

    def project_file(self, slug: str, name: str) -> Path:
        if "/" in name or "\\" in name or ".." in name:
            raise ValueError(f"Invalid project filename: {name}")
        return self.project_dir(slug) / name

    def handoff_dir(self, slug: str) -> Path:
        return self.project_dir(slug) / "handoffs"

    def source_file(self, source_id: str) -> Path:
        return self.processed_sources_dir / f"{source_id}.json"

    def write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def read_json(self, path: Path, default: Any | None = None) -> Any:
        if not path.exists():
            if default is not None:
                return default
            raise FileNotFoundError(path)
        return json.loads(path.read_text(encoding="utf-8"))

    def append_markdown_line(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            if path.stat().st_size > 0:
                handle.write("\n")
            handle.write(text.rstrip())
            handle.write("\n")

    @classmethod
    def validate_project_slug(cls, slug: str) -> None:
        if not cls.SLUG_PATTERN.fullmatch(slug):
            raise ValueError("Invalid project slug. Use lowercase letters, numbers, and hyphens only.")
