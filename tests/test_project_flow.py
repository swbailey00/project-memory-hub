from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from project_memory_hub.core import HandoffService, ProjectService
from project_memory_hub.importers import ChatGPTImporter


FIXTURE_DIR = Path(__file__).parent / "fixtures"


class ProjectFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.project_service = ProjectService(self.root)
        self.project_service.init_workspace()
        self.project_service.create_project("alpha", "Alpha Project", "Importer test project.")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_project_scaffold(self) -> None:
        project_dir = self.root / "projects" / "alpha"
        self.assertTrue((project_dir / "project.json").exists())
        self.assertTrue((project_dir / "notes.md").exists())
        self.assertEqual(json.loads((project_dir / "sources.json").read_text(encoding="utf-8")), [])

    def test_import_chatgpt_export_writes_normalized_source_and_project_link(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")
        self.project_service.add_source_link("alpha", source)

        normalized_path = self.root / source.normalized_path
        self.assertTrue(normalized_path.exists())

        normalized_payload = json.loads(normalized_path.read_text(encoding="utf-8"))
        self.assertEqual(normalized_payload["schema_version"], "1")
        self.assertEqual(normalized_payload["source"]["conversation_count"], 2)
        self.assertEqual(len(normalized_payload["conversations"]), 2)
        self.assertEqual(normalized_payload["conversations"][0]["title"], "Importer design discussion")
        self.assertEqual(normalized_payload["conversations"][1]["has_code_blocks"], True)

        sources_payload = json.loads((self.root / "projects" / "alpha" / "sources.json").read_text(encoding="utf-8"))
        self.assertEqual(len(sources_payload), 1)
        self.assertEqual(sources_payload[0]["conversation_count"], 2)
        self.assertEqual(sources_payload[0]["total_messages"], 4)

    def test_generate_handoff_includes_linked_source_counts(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")
        self.project_service.add_source_link("alpha", source)
        self.project_service.add_decision("alpha", "Use file storage", "Keeps V1 simple.")
        self.project_service.add_question("alpha", "Should imports support directories?", "Likely yes for exports.")

        handoff_service = HandoffService(self.root)
        md_path, json_path = handoff_service.generate("alpha")

        markdown = md_path.read_text(encoding="utf-8")
        json_payload = json.loads(json_path.read_text(encoding="utf-8"))

        self.assertIn("conversations=2", markdown)
        self.assertIn("messages=4", markdown)
        self.assertEqual(json_payload["handoff"]["decision_count"], 1)
        self.assertEqual(json_payload["handoff"]["open_question_count"], 1)

    def test_import_rejects_invalid_export_shape(self) -> None:
        importer = ChatGPTImporter(self.root)
        with self.assertRaisesRegex(ValueError, "expected a JSON array"):
            importer.import_export(FIXTURE_DIR / "chatgpt_export_invalid.json")

    def test_import_rejects_list_with_no_conversation_objects(self) -> None:
        importer = ChatGPTImporter(self.root)
        with self.assertRaisesRegex(ValueError, "no valid conversation objects"):
            importer.import_export(FIXTURE_DIR / "chatgpt_export_invalid_list.json")

    def test_import_accepts_object_wrapper_shape(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_object.json")

        normalized_payload = json.loads((self.root / source.normalized_path).read_text(encoding="utf-8"))
        self.assertEqual(normalized_payload["source"]["conversation_count"], 1)
        self.assertEqual(normalized_payload["conversations"][0]["excerpt"], "This one uses an object wrapper.")
        self.assertEqual(normalized_payload["conversations"][0]["create_time"], "2024-04-19T18:40:01Z")

    def test_import_accepts_directory_export(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_dir")

        normalized_payload = json.loads((self.root / source.normalized_path).read_text(encoding="utf-8"))
        self.assertEqual(normalized_payload["source"]["metadata"]["export_file_name"], "conversations.json")
        self.assertEqual(normalized_payload["conversations"][0]["title"], "Directory export shape")

    def test_cli_reports_invalid_slug_cleanly(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "project_memory_hub.cli.main",
                "project",
                "create",
                "Bad_Slug",
                "--name",
                "Bad Slug",
            ],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid project slug", result.stderr)

    def test_handoff_json_includes_detailed_source_highlights(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")
        self.project_service.add_source_link("alpha", source)

        handoff_service = HandoffService(self.root)
        _, json_path = handoff_service.generate("alpha")
        json_payload = json.loads(json_path.read_text(encoding="utf-8"))

        self.assertEqual(len(json_payload["detailed_sources"]), 1)
        self.assertEqual(json_payload["detailed_sources"][0]["highlights"][0]["title"], "Importer design discussion")

    def test_note_decision_and_question_updates_project_files(self) -> None:
        self.project_service.append_note("alpha", "Capture project memory in plain files.")
        decision = self.project_service.add_decision("alpha", "Stay local-first", "Matches product goals.")
        question = self.project_service.add_question("alpha", "Support more exporters later?", "Likely yes.")

        notes_text = (self.root / "projects" / "alpha" / "notes.md").read_text(encoding="utf-8")
        decisions = json.loads((self.root / "projects" / "alpha" / "decisions.json").read_text(encoding="utf-8"))
        questions = json.loads((self.root / "projects" / "alpha" / "questions.json").read_text(encoding="utf-8"))

        self.assertIn("Capture project memory in plain files.", notes_text)
        self.assertEqual(decisions[0]["id"], decision.id)
        self.assertEqual(questions[0]["id"], question.id)

    def test_list_projects_ignores_extra_fields(self) -> None:
        project_path = self.root / "projects" / "alpha" / "project.json"
        payload = json.loads(project_path.read_text(encoding="utf-8"))
        payload["future_field"] = "still fine"
        project_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        projects = self.project_service.list_projects()

        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0].slug, "alpha")

    def test_append_note_raises_when_notes_file_is_missing(self) -> None:
        notes_path = self.root / "projects" / "alpha" / "notes.md"
        notes_path.unlink()

        with self.assertRaisesRegex(FileNotFoundError, "Project notes not found"):
            self.project_service.append_note("alpha", "This should fail.")

    def test_project_list_cli_outputs_known_project(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "project_memory_hub.cli.main",
                "project",
                "list",
            ],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn("alpha\tAlpha Project\tactive", result.stdout)

    def test_handoff_skips_path_traversal_source_entries(self) -> None:
        sources_path = self.root / "projects" / "alpha" / "sources.json"
        sources_path.write_text(
            json.dumps(
                [
                    {
                        "source_id": "bad",
                        "title": "Bad Source",
                        "source_type": "chatgpt_export",
                        "normalized_path": "..\\..\\README.md",
                        "conversation_count": 0,
                        "total_messages": 0,
                    }
                ],
                indent=2,
            ),
            encoding="utf-8",
        )

        handoff_service = HandoffService(self.root)
        md_path, json_path = handoff_service.generate("alpha")
        markdown = md_path.read_text(encoding="utf-8")
        payload = json.loads(json_path.read_text(encoding="utf-8"))

        self.assertIn("No conversation highlights available.", markdown)
        self.assertEqual(payload["detailed_sources"][0]["highlights"], [])

    def test_back_to_back_imports_use_distinct_paths_and_ids(self) -> None:
        importer = ChatGPTImporter(self.root)
        first = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")
        second = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")

        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first.stored_raw_path, second.stored_raw_path)
        self.assertTrue((self.root / first.normalized_path).exists())
        self.assertTrue((self.root / second.normalized_path).exists())

    def test_invalid_import_does_not_create_raw_or_processed_records(self) -> None:
        importer = ChatGPTImporter(self.root)
        raw_before = list((self.root / "data" / "raw" / "imports").glob("*"))
        processed_before = list((self.root / "data" / "processed" / "sources").glob("*.json"))

        with self.assertRaisesRegex(ValueError, "no valid conversation objects"):
            importer.import_export(FIXTURE_DIR / "chatgpt_export_invalid_list.json")

        raw_after = list((self.root / "data" / "raw" / "imports").glob("*"))
        processed_after = list((self.root / "data" / "processed" / "sources").glob("*.json"))
        self.assertEqual(raw_before, raw_after)
        self.assertEqual(processed_before, processed_after)

    def test_back_to_back_handoffs_do_not_overwrite_each_other(self) -> None:
        importer = ChatGPTImporter(self.root)
        source = importer.import_export(FIXTURE_DIR / "chatgpt_export_sample.json")
        self.project_service.add_source_link("alpha", source)

        handoff_service = HandoffService(self.root)
        first_md, first_json = handoff_service.generate("alpha")
        second_md, second_json = handoff_service.generate("alpha")

        self.assertNotEqual(first_md.name, second_md.name)
        self.assertNotEqual(first_json.name, second_json.name)
        self.assertTrue(first_md.exists())
        self.assertTrue(second_md.exists())
        self.assertTrue(first_json.exists())
        self.assertTrue(second_json.exists())


if __name__ == "__main__":
    unittest.main()
