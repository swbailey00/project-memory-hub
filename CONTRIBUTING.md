# Contributing

Thanks for contributing to `project-memory-hub`.

## Project Rules

- Keep V1 local-first and file-first.
- Preserve raw imports exactly.
- Favor readable Python and plain file formats over clever abstractions.
- Do not add cloud services, telemetry, or heavy dependencies without a strong reason.
- Keep projects as the main organizing unit.

## Development Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

Run tests:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests -v
```

## Scope Guidance

Before adding a new subsystem, ask whether it improves the V1 workflow or just makes the code feel academically important.

Good contributions:

- importer robustness
- better handoff packets
- clearer CLI UX
- tests
- documentation

Out of scope for V1 unless trivial:

- embeddings
- web UI
- database-first redesigns
- automatic AI summarization as source of truth
- Codex-native reconstruction fantasies

