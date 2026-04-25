from __future__ import annotations

from dataclasses import fields
from pathlib import Path

from project_memory_hub.models import Decision, OpenQuestion, Project, Source
from project_memory_hub.storage import FileSystemStore


class ProjectService:
    def __init__(self, root: Path) -> None:
        self.store = FileSystemStore(root)

    def _require_project(self, slug: str) -> None:
        if not self.store.project_dir(slug).exists():
            raise FileNotFoundError(f"Project not found: {slug}")

    def init_workspace(self) -> None:
        self.store.ensure_base_structure()

    def create_project(self, slug: str, name: str, description: str = "") -> Project:
        self.store.ensure_base_structure()
        self.store.validate_project_slug(slug)
        project_dir = self.store.project_dir(slug)
        if project_dir.exists():
            raise ValueError(f"Project already exists: {slug}")

        project_dir.mkdir(parents=True, exist_ok=False)
        self.store.handoff_dir(slug).mkdir(parents=True, exist_ok=True)

        project = Project(slug=slug, name=name, description=description)
        self.store.write_json(self.store.project_file(slug, "project.json"), project.to_dict())
        self.store.project_file(slug, "notes.md").write_text(f"# {name} Notes\n", encoding="utf-8")
        self.store.write_json(self.store.project_file(slug, "decisions.json"), [])
        self.store.write_json(self.store.project_file(slug, "questions.json"), [])
        self.store.write_json(self.store.project_file(slug, "sources.json"), [])
        return project

    def list_projects(self) -> list[Project]:
        self.store.ensure_base_structure()
        projects: list[Project] = []
        project_fields = {field.name for field in fields(Project)}
        for project_file in sorted(self.store.projects_dir.glob("*/project.json")):
            payload = self.store.read_json(project_file)
            filtered_payload = {key: value for key, value in payload.items() if key in project_fields}
            projects.append(Project(**filtered_payload))
        return projects

    def append_note(self, slug: str, text: str) -> None:
        self._require_project(slug)
        notes_path = self.store.project_file(slug, "notes.md")
        if not notes_path.exists():
            raise FileNotFoundError(f"Project notes not found for: {slug}")
        self.store.append_markdown_line(notes_path, f"- {text}")

    def add_decision(self, slug: str, summary: str, rationale: str) -> Decision:
        self._require_project(slug)
        decision = Decision(summary=summary, rationale=rationale)
        decisions_path = self.store.project_file(slug, "decisions.json")
        decisions = self.store.read_json(decisions_path, default=[])
        decisions.append(decision.to_dict())
        self.store.write_json(decisions_path, decisions)
        return decision

    def add_question(self, slug: str, question: str, context: str = "") -> OpenQuestion:
        self._require_project(slug)
        record = OpenQuestion(question=question, context=context)
        questions_path = self.store.project_file(slug, "questions.json")
        questions = self.store.read_json(questions_path, default=[])
        questions.append(record.to_dict())
        self.store.write_json(questions_path, questions)
        return record

    def add_source_link(self, slug: str, source: Source) -> None:
        self._require_project(slug)
        sources_path = self.store.project_file(slug, "sources.json")
        links = self.store.read_json(sources_path, default=[])
        links = [item for item in links if item.get("source_id") != source.id]
        links.append(
            {
                "source_id": source.id,
                "title": source.title,
                "source_type": source.source_type,
                "stored_raw_path": source.stored_raw_path,
                "normalized_path": source.normalized_path,
                "conversation_count": source.conversation_count,
                "total_messages": source.metadata.get("total_messages"),
                "linked_at": source.imported_at,
            }
        )
        self.store.write_json(sources_path, links)
