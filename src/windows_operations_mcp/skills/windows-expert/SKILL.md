---
name: windows-expert
description: Windows administration with the Windows Operations MCP server - registry hardening, local accounts, services, processes, networking, environment, archives and JSON, with safe-mode patterns and diagnostic workflows.
---

# Windows Operations Expert

Operational logic and safe-mode patterns for managing Windows systems with this server.
It prioritizes system integrity (safe-mode registry operations, audit before change) and
observable data (PowerShell objects, structured tool results).

Tool names below are the ones this server registers (`winops_<area>_<operation>`).

## Core Philosophy
- **Industrial Reductionism**: All system states are observable data points.
- **PowerShell-First**: Favor PowerShell (`winops_cmd_powershell`) for complex queries and
  administrative tasks, because it returns objects rather than text.
- **Telemetry-Aware**: Tools report through `ctx.info` and `ctx.report_progress`; watch them
  during long operations.

## Tool Interaction Patterns

### 1. Registry Hardening (`winops_reg_*`)
- **Pattern**: Always read (`winops_reg_read`) or export (`winops_reg_export`) before a write.
- **Safe Mode**: `safe_mode=True` (the default on `winops_reg_write` and `winops_reg_delete`)
  exports the target key before any destructive action, to `~/.dsh/mcp/reg_backups`
  (override with `WINOPPS_REG_BACKUP_DIR`).
- **Hardening example**: remove an unwanted autostart entry with
  `winops_reg_delete(hive="HKLM", key_path=r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", value_name="UnwantedApp")`;
  a backup is created first.

### 2. Local Account Management (`winops_accounts_*`)
- **Pattern**: List users (`winops_accounts_list_users`) before adding users or changing passwords.
- **Groups**: Use `winops_accounts_manage_group(group, username, action)` to enforce the
  Principle of Least Privilege (PoLP).
- **Audit**: Run `winops_accounts_group_members(group="Administrators")` to find privilege creep.

### 3. Networking & Perimeter (`winops_net_*`)
- **Firewall**: Use `winops_net_firewall_list` before `winops_net_firewall_add`.
- **Diagnostics**: Start network troubleshooting with `winops_net_diag`, which flushes the DNS
  cache and returns `ipconfig /all`.

### 4. Environment Surgery (`winops_env_*`)
- **Persistence**: Distinguish the `user` and `system` scopes (`scope=` on `winops_env_set`,
  `winops_env_get`, `winops_env_list`, `winops_env_delete`).
- **Synchronization**: `winops_env_set` broadcasts `WM_SETTINGCHANGE` after writing, so new
  processes see the change; processes already running keep their old environment.

## Diagnostic Workflows

### Process Anomalies
If a process is consuming excessive resources:
- Use `winops_process_resources` for the system-wide picture and `winops_process_info(pid)` to
  examine that process (memory, threads).
- There is no process-tree tool. List child processes with `winops_cmd_powershell`:
  `Get-CimInstance Win32_Process -Filter "ParentProcessId=<pid>" | Select ProcessId, Name, CommandLine`
- If the process name is unknown, ask for advice (the `agentic_system_hardening` and
  `autonomous_troubleshooter` tools sample the client LLM).

### Service Management
When troubleshooting a failed Windows service:
- Use `winops_svc_status(service_name)`.
- Check the event log with `winops_cmd_powershell`:
  `Get-WinEvent -FilterHashtable @{LogName='System'; ID=7036; ProviderName='Service Control Manager'} -MaxEvents 5`

### File & Archive Ops
For large file operations:
- Pass `working_directory` to `winops_cmd_powershell` / `winops_cmd_cmd` so relative paths
  resolve correctly.
- Before extracting, list the archive with `winops_archive_list(path)`; it reads the archive's
  index and fails on a damaged archive. There is no separate archive test tool.

## Agentic Workflows

### Thinking Pattern: Autonomous Hardening
1. **Inventory**: `winops_auto_wmi_query(wmi_class="Win32_OperatingSystem")` to identify the environment.
2. **Audit**: `winops_accounts_list_users` or `winops_svc_list`.
3. **Diagnostic Sampling**: Use sampling (`ctx.sample()`, SEP-1577) with a reasoning prompt to
   identify vulnerabilities in the inventory; `agentic_system_hardening` does this end to end.
4. **Remediation**: Apply changes with `winops_reg_*` or `winops_svc_*`.
5. **Verification**: Re-audit and write the results to a status report with `winops_json_write`.

### Workflow Introspection
Tools in this server use `ctx: Context` for telemetry. Progress logs and sampling advice are
visible in the Windows Operations webapp (frontend port 10749).

## Safety Protocols
- **Timeout Management**: Command execution is capped at 300 s (`timeout_seconds` 1-300).
- **Path Resolution**: Always use absolute paths unless `working_directory` is explicitly set and verified.
- **Zero Deletion Without Verification**: Never use `-Force` (Remove-Item) unless the target was
  explicitly audited in the previous step.
- **Safe Mode Enforcement**: Never disable registry `safe_mode` without a risk assessment.
- **Sampling First**: Use sampling before bulk remediation to confirm policy alignment.
- **No Redundancy**: Do NOT use this server for generic file CRUD (use `filesystem-mcp`).

---

*Author: Sandra Schipal (Vienna, AT)*
*Industrial Grade v14.1.0 Gold Standard Compliance*
