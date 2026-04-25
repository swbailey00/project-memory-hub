from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from project_memory_hub.core import ProjectService
from project_memory_hub.exporters import HandoffExporter
from project_memory_hub.importers import ChatGPTImporter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pmh", description="Project Memory Hub CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Create base workspace folders")

    project_parser = subparsers.add_parser("project", help="Project operations")
    project_subparsers = project_parser.add_subparsers(dest="project_command", required=True)

    project_create = project_subparsers.add_parser("create", help="Create a project")
    project_create.add_argument("slug")
    project_create.add_argument("--name", required=True)
    project_create.add_argument("--description", default="")

    project_subparsers.add_parser("list", help="List projects")

    note_parser = subparsers.add_parser("note", help="Project notes")
    note_subparsers = note_parser.add_subparsers(dest="note_command", required=True)
    note_add = note_subparsers.add_parser("add", help="Append a note")
    note_add.add_argument("project_slug")
    note_add.add_argument("text")

    decision_parser = subparsers.add_parser("decision", help="Project decisions")
    decision_subparsers = decision_parser.add_subparsers(dest="decision_command", required=True)
    decision_add = decision_subparsers.add_parser("add", help="Add a decision")
    decision_add.add_argument("project_slug")
    decision_add.add_argument("--summary", required=True)
    decision_add.add_argument("--rationale", required=True)

    question_parser = subparsers.add_parser("question", help="Project open questions")
    question_subparsers = question_parser.add_subparsers(dest="question_command", required=True)
    question_add = question_subparsers.add_parser("add", help="Add an open question")
    question_add.add_argument("project_slug")
    question_add.add_argument("--question", required=True)
    question_add.add_argument("--context", default="")

    import_parser = subparsers.add_parser("import", help="Import external sources")
    import_subparsers = import_parser.add_subparsers(dest="import_command", required=True)
    import_chatgpt = import_subparsers.add_parser("chatgpt", help="Import a ChatGPT export file")
    import_chatgpt.add_argument("project_slug")
    import_chatgpt.add_argument("export_path")

    handoff_parser = subparsers.add_parser("handoff", help="Generate handoff packets")
    handoff_subparsers = handoff_parser.add_subparsers(dest="handoff_command", required=True)
    handoff_generate = handoff_subparsers.add_parser("generate", help="Generate Markdown and JSON handoff files")
    handoff_generate.add_argument("project_slug")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    root = Path.cwd()
    parser = build_parser()
    args = parser.parse_args(argv)
    project_service = ProjectService(root)

    try:
        if args.command == "init":
            project_service.init_workspace()
            print(f"Initialized workspace at {root}")
            return 0

        if args.command == "project":
            if args.project_command == "create":
                project = project_service.create_project(args.slug, args.name, args.description)
                print(f"Created project '{project.slug}'")
                return 0
            if args.project_command == "list":
                for project in project_service.list_projects():
                    print(f"{project.slug}\t{project.name}\t{project.status}")
                return 0

        if args.command == "note" and args.note_command == "add":
            project_service.append_note(args.project_slug, args.text)
            print(f"Added note to '{args.project_slug}'")
            return 0

        if args.command == "decision" and args.decision_command == "add":
            decision = project_service.add_decision(args.project_slug, args.summary, args.rationale)
            print(f"Recorded decision '{decision.id}' for '{args.project_slug}'")
            return 0

        if args.command == "question" and args.question_command == "add":
            question = project_service.add_question(args.project_slug, args.question, args.context)
            print(f"Recorded open question '{question.id}' for '{args.project_slug}'")
            return 0

        if args.command == "import" and args.import_command == "chatgpt":
            importer = ChatGPTImporter(root)
            source = importer.import_export(Path(args.export_path))
            project_service.add_source_link(args.project_slug, source)
            print(f"Imported source '{source.id}' into '{args.project_slug}'")
            return 0

        if args.command == "handoff" and args.handoff_command == "generate":
            exporter = HandoffExporter(root)
            md_path, json_path = exporter.generate(args.project_slug)
            print(f"Generated handoff files:\n- {md_path}\n- {json_path}")
            return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    parser.error("Unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
