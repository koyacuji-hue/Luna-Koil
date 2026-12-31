# Luna Koil

Luna Koil is a local Windows AI assistant with SQLite-backed memory, task verification, and supervised desktop dry-run controls.

**v0.4** · [Sprint 05 results](SPRINT05_ACCEPTANCE.md) · [MIT License](LICENSE)

## Architecture

Luna Koil ships with self-contained Python packages for workspace safety, local memory, and supervised desktop simulation:

- [`luna_memory`](luna_memory/) — local SQLite memory store (`LocalMemoryStore`), lexical relevance recall, workspace path policy (`normalize_workspace_path`, `is_sensitive_path`), privilege guard (`requires_elevated_privileges`), and bounded failure-streak recovery (`advance_failure_count`). Uses `LUNA_DATA_DIR` for local state with zero network calls.
- [`luna_hands`](luna_hands/) — line-oriented command parser (`parse_script`, `quote_arg`), deny-by-default safety guard (`ActionGuard`), monotonic session clock (`MonotonicClock`), and simulation-first runner (`ActionRunner`, `DryRunSink`) that validates and maps actions without injecting global OS input.
- [`developer/service.py`](developer/service.py) — connects the local dashboard to bounded tasks.
- [`developer/engine.py`](developer/engine.py) — manages workspace checks, local memory, and verification.
- [`developer/desktop.py`](developer/desktop.py) — simulates validated plans on a synthetic 800 × 600 display and supports optional plain-text replay into a private Windows `EDIT` control.
- [`developer/mind.py`](developer/mind.py) — records decisions, audit events, and approval gates.

## Try the offline unit tests

From the repository root, run the standard-library unit tests with Python 3.12+ (works on Linux, macOS, and Windows with no model, credentials, or desktop access):

```sh
cd developer
python3 -m unittest -v test_luna_hands test_luna_memory test_sprint2_reasoning test_sprint2_experience
```

- `test_luna_hands` — verifies command parsing, bounds checks, safety-guard blocks (including key chords, secrets, unfocused typing, and live-mode restrictions), dry-run simulation, and `desktop.preview` / `desktop.plan`.
- `test_luna_memory` — verifies local SQLite memory persistence and recall, path traversal/sensitivity filtering, privilege checks, and failure-streak recovery.
- `test_sprint2_reasoning` & `test_sprint2_experience` — verify structured reasoning plans and experience provenance.

Windows-only tests (such as `test_sprint2_perception`, `checks.py`, `verify_desktop.py`, and `verify_s05.py`) require Windows APIs (`user32`, `ProgramFiles(x86)`, Microsoft Edge, and a local model server).

## Windows setup notes

The full Windows runtime is experimental. Review [`developer/start.ps1`](developer/start.ps1) for local Python, LM Studio, CUDA, and GGUF paths before launching `Start-Luna.cmd` in a disposable Windows workspace. Model weights and their terms are separate from this repository.

> Note: The v0.3 RSA-signed recipe fixture files (`recipe5.ps1`, `recipe5.sha256`, `recipe5.sig`) were removed in v0.4 because `engine.py` was rewritten to use `luna_memory`. If you use `fieldkit.py` on Windows and want signed integrity verification, re-sign a fresh manifest with your own key.

## License

MIT License — Copyright (c) 2026 Gorilla Works. See [LICENSE](LICENSE).
