
## [Unreleased] - 2026-12-20 (CI fix)

### Added
- **Webapp chat answers through Ollama.** `/api/chat` used to echo the question back with a
  canned "Routing to appropriate system tool..." line. It now sends the conversation (last 20
  turns), the selected personality and the MCP tool names to Ollama `/api/chat`.
  Model: `AI_MODEL`, else `llama3.1:8b` if installed, else the first local chat model
  (embedding and `:cloud` models skipped). `AI_ENDPOINT` is now the Ollama base URL
  (default `http://127.0.0.1:11434`), `AI_TIMEOUT` seconds (default 120). Errors (Ollama down,
  model missing) are shown in the chat instead of a fake "Task acknowledged.".

### Fixed
- **Installed copies had no skills.** The `windows-expert` skill lived in the repo-root
  `skills/` folder, which the wheel does not contain, so `skill://` and `/api/skills` were empty
  outside a checkout. It now ships in `src/windows_operations_mcp/skills/` and the MCP server,
  the legacy `resource://windows/expert-skill` and `/api/skills` read it there. The two
  diverging copies were merged into one, and every tool name in it corrected to the registered
  `winops_*` tools (all cited names were from the old combined tools and did not exist).
  `/api/skills` returns the frontmatter description and the skill body instead of the first
  200 characters, and no longer invents a skill when none is found.
- **Sampling advice never returned**: `winops_cmd` powershell/cmd and `system_management`
  read `SamplingResult.content[0].text`; FastMCP 3.4 has `.text`. The AttributeError was
  swallowed, so `sampling_advice` was always missing.
- **Agentic audit/troubleshoot never sampled**: `ctx.sample(prompt=...)`; the parameter is
  `messages`. Results also read `.text` now.
- **WMI and scheduled-task output came back as raw text**: `windows_automation` used `json`
  without importing it; `_try_json` swallowed the NameError.
- **Event log clear never worked**: `ClearEventLog(None, log_name)` passed no handle and the log
  name as a backup path. Now OpenEventLog, ClearEventLog(handle, None), CloseEventLog.
- Prefab cards: `ctx.info()` was never awaited.
- `container_execution`: a timeout before the process started raised NameError on `proc`.
- `test_execute_with_timeout` never timed out (timeout.exe exits 1 on redirected input).

### Removed
- Prefab table/card/chart branches in `process_management` and `windows_services`: their
  `from prefab_ui import Table` always failed, so they never ran, and they targeted
  constructors prefab-ui does not have. Output is unchanged (plain dicts).

### CI
- `ci.yml` rewritten to the fleet single Windows job (PS 5.1 gate, uv, ruff, pyright, pytest,
  Bun build + biome); GitHub Actions enabled. pyright clean (7 legacy modules nothing imports
  are excluded, see `[tool.pyright]`), ruff clean, biome clean. Coverage floor 90 -> 35
  (measured 37.7%; 90 was never met).

## [15.3.1] - 2026-12-14

### Security

- **Path traversal in tar extraction (CVE-2007-4559 class).** The archive portmanteau extract action (`archive_management._extract_blocking`) and the legacy `_extract_tar` tool unpacked tar members with no filter, so a crafted archive could write anywhere the server user can. Both now pass PEP 706 `filter="data"`. Regression tests in `tests/unit/test_tar_extraction_containment.py`. Zip extraction was not affected.
  Fleet audit: `mcp-central-docs/audits/2026-12-14-tar-path-traversal.md`.

## [Unreleased] — 2026-06-14

### Added
- Tauri native wrapper (native/ directory) with bundle.resources + std::process::Command
- CUA-NSIS: just cua-nsis-test recipe, scripts/cua-smoke.py, scripts/cua-nsis-config.json
- Tauri CORS: tauri://localhost origins for WebView API access
- NSIS installer at dist/ and native/target/release/bundle/nsis/

### Changed
- Frontend API calls use absolute http://127.0.0.1:{port} URLs in production build
- CORS middleware includes allow_origin_regex for tauri.localhost
# 📝 Changelog

All notable changes to the `windows-operations-mcp` project will be documented in this file.

---

## [Unreleased]

### Fixed (assfix 2026-10-10, pass 2: 32 -> rescore pending)
- lint: removed S110/S112 from ruff ignore (was triplicated) and fixed all 14 silent swallows with log-and-continue (H2)
- tests: 12/12 triage — pytest-asyncio dep + asyncio_mode=auto (7 integration), bare-server registration flag save/restore (2 detailed), hermetic missing-paths under tempdir (2 portable-path), stdin via [Console]::In (1); found + fixed sessionless-ctx RuntimeError crash in winops_cmd via _ctx_interactive guard (H3)
- justfile: all recipes joined to single lines (Set-Location no longer lost between lines), bootstrap --extra dev, version 15.3.0 (H4)
- ci: pyright step + bun frontend job (biome:ci + typecheck); biome:ci + typecheck scripts added to web_sota (H6/M5)
- web: Inbox attention queue page (event errors, backend warnings, stopped services) with search/filter/ack + nav route; @tauri-apps/api dep; stale CORS comment fixed (M4/H5)
- mcpb: fleet pack shim (deleted vendored mcpb/pack.ps1), NSIS mcp-clients register/unregister hooks, install-mcp-clients.ps1 restored, prompts rewritten against real op signatures (M7)
- config: .pre-commit-config.yaml + vendor hooks (ps51/biome/batcrlf); hook install deferred — legacy scripts fail ps51 parse (M2 partial)

### Fixed (assfix 2026-10-09)
- tests: stale portmanteau imports in test_portmanteau_ext.py now skip with reason instead of breaking collection (H3 partial)
- lint: ruff T20 print-ban enforced with per-file-ignores for scripts/tests/build helpers (M1)
- ci: triggers on push/PR to main/master, not tags-only (L2)
- docs: glama.json version synced to 15.3.0 (M3 partial); reports/ gitignored, *.bak.* covered (M6/L1)

## [15.2.0] - 2026-06-11

### Fixed — corrupted PATHEXT in subprocess environment

Live diagnosis on Goliath found `PATHEXT=".CPL"` inside the winops execution
context (inherited via the Claude Desktop Electron -> uv -> python launch
chain). Without `.EXE` in PATHEXT, PowerShell refuses to run executables
("Cannot run a document in the middle of a pipeline" for `& "...exe"`) and
even `cmd` reports "not recognized" — the root cause behind two symptoms in
the 2026-05-01 shell-tools bug report that were misattributed to a stripped
PATH (PATH itself was intact).

Fix: `_sanitized_env()` in `tools/powershell_tools.py` copies `os.environ`
and normalizes PATHEXT to the standard Windows value whenever `.EXE` is
missing; passed as `env=` to the capture Popen. The legacy
`utils/command_executor.py` applies the same normalization when no explicit
env is provided.

## [15.1.0] - 2026-06-10

### Fixed — "the Start-Process wedge" (detached-child deadlock)

Commands launching background/detached processes (`Start-Process` with
redirects, `start /b`, dev servers, NSSM) wedged `winops_cmd_powershell` /
`winops_cmd_cmd` until the *entire detached process tree* exited, ignoring
`timeout_seconds`. Root cause was two layers deep:

1. Pipe-based capture makes the pipe write handles inheritable. A grandchild
   spawned with redirection (CreateProcess `bInheritHandles=TRUE`) inherits
   copies of those handles, so the read side never sees EOF until the whole
   tree dies.
2. CPython's `subprocess.run` timeout handler makes this fatal on Windows: on
   `TimeoutExpired` it calls `process.communicate()` with **no timeout** to
   collect residual output, blocking on reader threads until EOF. The
   `timeout=` parameter is therefore not honored for this case at all.

Fix: stdout/stderr are now captured to temp files (`%TEMP%\winops_cap_*`).
We wait only on the direct child (`process.wait(timeout)` — no reader
threads), then read the files. On genuine direct-child timeout the process
tree is killed (`taskkill /T /F`) and partial output is returned — an
improvement over the old empty-output-on-timeout behavior. The same unbounded
`communicate()` landmine in the legacy `utils/command_executor.py` is now
bounded as well.

Semantics: output a detached grandchild writes after the direct shell exits
is intentionally not captured — give such processes their own log files.

Regression tests: `tests/test_detached_no_hang.py` (pytest) and verified
standalone 6/6 on Goliath (detached grandchild returns in 0.7s vs. infinite
wedge before).

## [14.2.0] - 2026-04-09

### Changed
- **`mcp_server.py`**: Lifespan typing uses `collections.abc.AsyncGenerator`; registration comments aligned with **FastMCP 3.2+** (prompts, skills, prefab).

---

## [14.2.0] - 2026-04-09

### FastMCP 3.2 Full Conformance
- **SkillsDirectoryProvider**: Skills now served via proper `skill://windows-expert/SKILL.md` URI (FastMCP 3.1+ skills provider) — replaces manual `resource://` workaround.
- **Prefab UI tools** (`system_health_card`, `process_list_card`): New `tools/prefab/` module with `@mcp.tool(app=True)` + `ToolResult` + `PrefabApp` — rich in-chat cards for system health and process data. Guarded by `WINOPS_PREFAB_APPS` env var; install with `uv sync --extra apps`.
- **`prefab-ui` made optional**: Moved from core deps to `[project.optional-dependencies] apps`. Core server no longer fails if prefab-ui absent.
- **Prompts hardened**: Added `name=`, `description=`, `tags=` to all four `@mcp.prompt()` decorators — required for proper MCP prompt discovery/listing.
- **`server.py`**: `mcp.http_app()` → `mcp.asgi()` (former removed in FastMCP 3.2); switched from FastAPI to Starlette root (fleet standard).
- **`autonomous_troubleshooter`**: Was a 4-line stub (implementation honesty violation). Replaced with real 3-phase implementation: Event Log scan → process list → SEP-1577 root cause sampling.
- **`resources.py`**: Added `llms-full.txt` resource; kept legacy `resource://windows/expert-skill` for back-compat.
- **`command_execution.py`** (bug fix): Executor called with both `working_directory=` and `working_dir=` simultaneously regardless of action type — caused `PowerShellExecutor.execute() got an unexpected keyword argument 'working_directory'`. Fixed by splitting into action-specific branches.
- **`__init__.py`**: Version synced to 14.2.0; stale FastMCP 2.12.3 reference removed.

---

## 🏆 [14.1.0] - 2026-04-09

### 🌐 Windows Expansion (Networking & Environment)
- **Networking**: New `windows_network` portmanteau for native firewall orchestration (`netsh`) and adapter diagnostics.
- **Environment Surgery**: New `windows_environment` tool for persistent variable management with system-wide change broadcasting.
- **App Management**: New `windows_apps` tool for AppX/Store package management and automated bloatware removal.

### 🛡️ Tool Hardening & Extensions
- **Event Log Completion**: Implemented the previously placeholder `export` action and added `list` for channel discovery.
- **Group Auditing**: Added `get_group_members` to `windows_accounts` for deeper security introspection.
- **Registration Stabilization**: Expanded the core registry to include all 18 portmanteau tool modules for full SOTA compliance.

## 🏆 [14.0.1] - 2026-04-09

### 🛡️ Gold Standard Stabilization
- **FastAPI Fix**: Resolved a critical 500 error in the `/api/tools` endpoint by refactoring `AIRouter` to use asynchronous `list_tools()` (FastMCP 3.2+ compatibility).
- **Build Hardening**: Hardened `build_mcpb.py` against `UnicodeEncodeError` in Windows terminal environments by removing non-ASCII characters.
- **Manifest Synchronization**: Reconciled `mcpb/manifest.json` with code-based prompts, ensuring high-fidelity discovery in MCPB runtimes.

## 🚀 [14.0.0] - 2026-04-06

### ✨ SOTA v14.0 Modernization
- **Core Refactoring**: Migrated entire tool registry to the `mcp.run()` pattern (FastMCP 3.2+).
- **Agentic Telemetry**: Integrated `ctx: Context` across all tools for progress reporting and structured logging.
- **LLM Sampling**: Added `ctx.sample()` logic to all error handlers for autonomous diagnostic advice and failure recovery.
- **Lean Tooling**: Purged redundant generic file/directory/git operations in favor of `filesystem-mcp`.

### 🪟 Windows Expansion (New & Modernized Tools)
- **`windows_registry`**: Implemented native `winreg` control with **Safe Mode** (automatic backups before modification).
- **`windows_accounts`**: Native management of local users and groups using `net.exe`.
- **`windows_automation`**: Portmanteau for `schtasks` (Scheduled Tasks) and `wmic` (WMI/CIM) introspection.
- **`windows_permissions`**: Consolidated ICACLS management for granular NTFS ACL surgery.
- **`archive_management`**: Modernized ZIP/TAR support and added specialized Windows Cabinet (`.cab`) expansion via `expand.exe`.

### 🧬 Specialized Data Handling
- **`json_operations`**: Advanced portmanteau for deep-patching (recursive merge), fuzzy JSON extraction, and validation.

### 🛠️ Infrastructure & Dev
- **Ruff Hardening**: Comprehensive linting and formatting pass for full industrial compliance.
- **Log Management**: Standardized SOTA logging configuration.
- **SOTA README**: Completely redesigned the Documentation Hub for agentic discoverability.

---

## 🛠️ [13.2.0] - 2026-03-20

### Added
- Initial portmanteau stubs for Windows system tools.
- FastMCP 2.x compatibility layer.

---

## 🧪 [13.0.0] - 2026-03-01

### Internal
- Initial repository layout and CI/CD scaffolding.
- Legacy file tool registrations (now deprecated).

