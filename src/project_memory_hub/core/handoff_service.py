from __future__ import annotations

import json
from pathlib import Path

from project_memory_hub.models import Handoff
from project_memory_hub.models.common import unique_token
from project_memory_hub.storage import FileSystemStore


class HandoffService:
    def __init__(self, root: Path) -> None:
        self.store = FileSystemStore(root)

    def generate(self, slug: str) -> tuple[Path, Path]:
        self.store.validate_project_slug(slug)
        project = self.store.read_json(self.store.project_file(slug, "project.json"))
        decisions = self.store.read_json(self.store.project_file(slug, "decisions.json"), default=[])
        questions = self.store.read_json(self.store.project_file(slug, "questions.json"), default=[])
        sources = self.store.read_json(self.store.project_file(slug, "sources.json"), default=[])
        detailed_sources = self._load_detailed_sources(sources)
        notes_path = self.store.project_file(slug, "notes.md")
        notes_text = notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""

        handoff = Handoff(
            project_slug=slug,
            included_source_ids=[item["source_id"] for item in sources],
            decision_count=len(decisions),
            open_question_count=len(questions),
            notes_path=str(notes_path.relative_to(self.store.root)),
        )

        handoff_token = unique_token()
        base_name = f"handoff_{handoff_token}"
        md_path = self.store.handoff_dir(slug) / f"{base_name}.md"
        json_path = self.store.handoff_dir(slug) / f"{base_name}.json"

        markdown = self._build_markdown(project, decisions, questions, sources, detailed_sources, notes_text, handoff)
        md_path.write_text(markdown, encoding="utf-8")
        json_payload = {
            "handoff": handoff.to_dict(),
            "project": project,
            "decisions": decisions,
            "questions": questions,
            "sources": sources,
            "detailed_sources": detailed_sources,
            "notes": notes_text,
        }
        json_path.write_text(json.dumps(json_payload, indent=2), encoding="utf-8")
        return md_path, json_path

    def _load_detailed_sources(self, sources: list[dict]) -> list[dict]:
        detailed: list[dict] = []
        for item in sources:
            highlights = list(self._iter_source_highlights(item, limit=3))
            detailed.append(
                {
                    "source_id": item.get("source_id"),
                    "title": item.get("title"),
                    "conversation_count": item.get("conversation_count"),
                    "total_messages": item.get("total_messages"),
                    "highlights": highlights,
                }
            )
        return detailed

    def _build_markdown(
        self,
        project: dict,
        decisions: list[dict],
        questions: list[dict],
        sources: list[dict],
        detailed_sources: list[dict],
        notes_text: str,
        handoff: Handoff,
    ) -> str:
        lines = [
            f"# Handoff: {project['name']}",
            "",
            f"- Project slug: `{handoff.project_slug}`",
            f"- Generated at: `{handoff.generated_at}`",
            f"- Included sources: `{len(sources)}`",
            f"- Decisions: `{len(decisions)}`",
            f"- Open questions: `{len(questions)}`",
            "",
            "## Project Summary",
            "",
            project.get("description", "") or "No project description recorded yet.",
            "",
            "## Decisions",
            "",
        ]

        if decisions:
            lines.extend([f"- {item['summary']}: {item['rationale']}" for item in decisions])
        else:
            lines.append("- No decisions recorded yet.")

        lines.extend(["", "## Open Questions", ""])
        if questions:
            lines.extend([f"- {item['question']}" for item in questions])
        else:
            lines.append("- No open questions recorded yet.")

        lines.extend(["", "## Sources", ""])
        if sources:
            lines.extend(
                [
                    f"- {item['source_id']}: {item['title']} ({item['source_type']}, conversations={item.get('conversation_count')}, messages={item.get('total_messages')})"
                    for item in sources
                ]
            )
        else:
            lines.append("- No sources linked yet.")

        lines.extend(["", "## Conversation Highlights", ""])
        if detailed_sources:
            added_highlight = False
            for source in detailed_sources:
                for highlight in source.get("highlights", []):
                    title = highlight.get("title") or "Untitled conversation"
                    excerpt = highlight.get("excerpt") or "No excerpt available."
                    lines.append(f"- {title}: {excerpt}")
                    added_highlight = True
            if not added_highlight:
                lines.append("- No conversation highlights available.")
        else:
            lines.append("- No conversation highlights available.")

        lines.extend(["", "## Notes", "", notes_text.strip() or "No notes recorded yet.", ""])
        return "\n".join(lines)

    def _iter_source_highlights(self, item: dict, limit: int) -> list[dict]:
        payload = self._load_source_payload(item)
        if payload is None:
            return []
        conversations = payload.get("conversations", [])
        highlights = []
        for conversation in conversations[:limit]:
            if not isinstance(conversation, dict):
                continue
            highlights.append(
                {
                    "conversation_id": conversation.get("conversation_id"),
                    "title": conversation.get("title"),
                    "excerpt": conversation.get("excerpt"),
                    "message_count": conversation.get("message_count"),
                    "has_code_blocks": conversation.get("has_code_blocks"),
                }
            )
        return highlights

    def _load_source_payload(self, item: dict) -> dict | None:
        normalized_path = item.get("normalized_path")
        if not isinstance(normalized_path, str):
            return None
        path = (self.store.root / normalized_path).resolve()
        processed_root = self.store.processed_sources_dir.resolve()
        if not path.is_relative_to(processed_root):
            return None
        if not path.exists():
            return None
        return self.store.read_json(path)
