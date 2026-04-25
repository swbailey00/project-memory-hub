from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from project_memory_hub.models import Source
from project_memory_hub.models.common import unique_token
from project_memory_hub.storage import FileSystemStore


class ChatGPTImporter:
    def __init__(self, root: Path) -> None:
        self.store = FileSystemStore(root)

    def import_export(self, export_path: Path) -> Source:
        self.store.ensure_base_structure()
        export_file = self._resolve_export_file(export_path)
        conversations = self._load_conversations(export_file)

        import_token = unique_token()
        raw_dir = self.store.raw_imports_dir / f"{import_token}_chatgpt_export"
        raw_dir.mkdir(parents=True, exist_ok=False)
        stored_raw_path = raw_dir / export_file.name
        source_id = f"src_{import_token}_chatgpt_export"
        normalized_path = self.store.source_file(source_id)

        try:
            shutil.copy2(export_file, stored_raw_path)

            normalized_conversations = [self._normalize_conversation(item) for item in conversations]
            total_messages = sum(item["message_count"] for item in normalized_conversations)

            source = Source(
                id=source_id,
                source_type="chatgpt_export",
                title=f"ChatGPT import: {export_file.name}",
                original_path=str(export_file),
                stored_raw_path=str(stored_raw_path.relative_to(self.store.root)),
                normalized_path=str(normalized_path.relative_to(self.store.root)),
                conversation_count=len(normalized_conversations),
                notes="Raw export preserved and normalized into conversation summaries.",
                metadata={
                    "schema_version": "1",
                    "export_file_name": export_file.name,
                    "export_format": "chatgpt_conversations_json",
                    "total_messages": total_messages,
                },
            )
            normalized_payload = {
                "schema_version": "1",
                "source": source.to_dict(),
                "conversations": normalized_conversations,
            }
            self.store.write_json(normalized_path, normalized_payload)
            return source
        except Exception:
            if normalized_path.exists():
                normalized_path.unlink()
            shutil.rmtree(raw_dir, ignore_errors=True)
            raise

    def _resolve_export_file(self, export_path: Path) -> Path:
        if not export_path.exists():
            raise FileNotFoundError(export_path)
        if export_path.is_dir():
            candidate = export_path / "conversations.json"
            if candidate.exists():
                return candidate
            raise FileNotFoundError(f"Could not find conversations.json in directory: {export_path}")
        return export_path

    def _load_conversations(self, export_file: Path) -> list[dict[str, Any]]:
        try:
            payload = json.loads(export_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in ChatGPT export: {export_file}") from exc

        raw_conversations = self._extract_conversation_list(payload)
        if raw_conversations is None:
            raise ValueError(
                "Unsupported ChatGPT export format: expected a JSON array of conversations or an object containing one."
            )

        conversations: list[dict[str, Any]] = []
        for item in raw_conversations:
            if isinstance(item, dict):
                conversations.append(item)
        if not conversations:
            raise ValueError("Unsupported ChatGPT export format: conversation list contained no valid conversation objects.")
        return conversations

    def _extract_conversation_list(self, payload: Any) -> list[Any] | None:
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, dict):
            return None
        for key in ("conversations", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        export_data = payload.get("export_data")
        if isinstance(export_data, dict):
            nested = export_data.get("conversations")
            if isinstance(nested, list):
                return nested
        return None

    def _normalize_conversation(self, conversation: dict[str, Any]) -> dict[str, Any]:
        mapping = conversation.get("mapping")
        messages: list[dict[str, Any]] = []
        if isinstance(mapping, dict):
            for node in mapping.values():
                if isinstance(node, dict):
                    message = node.get("message")
                    if isinstance(message, dict):
                        normalized = self._normalize_message(message)
                        if normalized is not None:
                            messages.append(normalized)
        messages.sort(key=lambda item: item.get("create_time") or "")

        user_message_count = sum(1 for item in messages if item["role"] == "user")
        assistant_message_count = sum(1 for item in messages if item["role"] == "assistant")
        first_user_message = next((item["text"] for item in messages if item["role"] == "user" and item["text"]), "")
        excerpt = first_user_message or next((item["text"] for item in messages if item["text"]), "")
        last_message_time = next((item["create_time"] for item in reversed(messages) if item.get("create_time")), None)

        return {
            "conversation_id": str(conversation.get("id") or ""),
            "title": conversation.get("title") or "Untitled conversation",
            "create_time": self._coerce_timestamp(conversation.get("create_time")),
            "update_time": self._coerce_timestamp(conversation.get("update_time")),
            "message_count": len(messages),
            "user_message_count": user_message_count,
            "assistant_message_count": assistant_message_count,
            "excerpt": excerpt[:280],
            "has_code_blocks": any("```" in item["text"] for item in messages),
            "last_message_time": last_message_time,
        }

    def _normalize_message(self, message: dict[str, Any]) -> dict[str, str | None] | None:
        author = message.get("author")
        role = author.get("role") if isinstance(author, dict) else None
        if role not in {"user", "assistant", "system", "tool"}:
            return None
        return {
            "role": role,
            "text": self._extract_message_text(message),
            "create_time": self._coerce_timestamp(message.get("create_time")),
        }

    def _extract_message_text(self, message: dict[str, Any]) -> str:
        content = message.get("content")
        if not isinstance(content, dict):
            return ""
        parts = content.get("parts")
        if isinstance(parts, list):
            text_parts: list[str] = []
            for part in parts:
                if isinstance(part, str) and part.strip():
                    text_parts.append(part.strip())
                elif isinstance(part, dict):
                    text_value = part.get("text")
                    if isinstance(text_value, str) and text_value.strip():
                        text_parts.append(text_value.strip())
            return "\n\n".join(text_parts)
        text_value = content.get("text")
        if isinstance(text_value, str):
            return text_value.strip()
        return ""

    def _coerce_timestamp(self, value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).isoformat().replace("+00:00", "Z")
        if isinstance(value, str) and value.strip():
            return value
        return None
