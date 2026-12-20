"""
Windows Event Logs - SOTA v15.0 (FastMCP 3.2+ Projected Atomic Tools)

Atomic tools mounted under namespace "winops_evtlog":
  winops_evtlog/query  - Query recent events from a log channel
  winops_evtlog/list   - List available log channels
  winops_evtlog/export - Export a log channel to .evtx file
  winops_evtlog/clear  - Clear a log channel
"""

import asyncio
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from windows_operations_mcp.logging_config import get_logger
from windows_operations_mcp.utils import fail_response
from windows_operations_mcp.utils.wintext import decode_windows_output

logger = get_logger(__name__)


async def _wevtutil(*args: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "wevtutil.exe",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(decode_windows_output(stderr))
    return decode_windows_output(stdout)


_CHANNEL_CACHE: set[str] | None = None


async def _available_channels() -> set[str]:
    """Return the set of valid event log channel names (cached per process).

    Used to reject unknown channels up front. A failure to enumerate returns an
    empty set, which callers treat as "cannot validate" rather than "no valid
    channels", so a transient wevtutil problem never blocks legitimate queries.
    """
    global _CHANNEL_CACHE
    if _CHANNEL_CACHE is not None:
        return _CHANNEL_CACHE
    try:
        raw = await _wevtutil("el")
        _CHANNEL_CACHE = {line.strip() for line in raw.splitlines() if line.strip()}
    except Exception as exc:  # pragma: no cover - depends on host state
        logger.warning("Could not enumerate event log channels: %s", exc)
        return set()
    return _CHANNEL_CACHE


def _query_events_blocking(log_name: str, max_events: int, hours: int, event_id: int | None) -> list[dict]:
    import win32evtlog

    handle = win32evtlog.OpenEventLog(None, log_name)
    flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ
    cutoff = datetime.now() - timedelta(hours=hours)
    level_map = {1: "Error", 2: "Warning", 4: "Info", 8: "AuditSuccess", 16: "AuditFailure"}
    events = []
    try:
        while len(events) < max_events:
            batch = win32evtlog.ReadEventLog(handle, flags, 0)
            if not batch:
                break
            for ev in batch:
                # TimeGenerated is already a pywintypes.datetime (a datetime
                # subclass) - fromtimestamp() would choke on it.
                ev_time = ev.TimeGenerated
                if isinstance(ev_time, datetime):
                    ev_dt = ev_time
                else:
                    ev_dt = datetime.fromtimestamp(ev_time)
                if ev_dt < cutoff:
                    continue
                if event_id and ev.EventID != event_id:
                    continue
                events.append(
                    {
                        "timestamp": ev_dt.isoformat(),
                        "id": ev.EventID,
                        "source": ev.SourceName,
                        "level": level_map.get(ev.EventType, "Other"),
                        "message": ev.StringInserts[0] if ev.StringInserts else "",
                    }
                )
                if len(events) >= max_events:
                    break
    finally:
        win32evtlog.CloseEventLog(handle)
    return events


def register_windows_event_logs(parent_mcp: FastMCP) -> None:
    """Mount atomic event log tools under namespace 'winops_evtlog'."""
    ns = FastMCP(name="winops_evtlog", mask_error_details=True)

    @ns.tool(
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    )
    async def query(
        log_name: Annotated[
            str, Field(description="Log channel name (Application, System, Security, etc.).")
        ] = "Application",
        max_events: Annotated[int, Field(description="Max events to return (1-500).", ge=1, le=500)] = 50,
        time_range_hours: Annotated[int, Field(description="Lookback window in hours.", ge=1, le=720)] = 24,
        event_id: Annotated[int | None, Field(description="Filter by specific Event ID.")] = None,
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """Query recent events from a Windows Event Log channel.

        ## Return Format
        ```json
        {
          "success": bool,
          "log_name": str,
          "events": [{"timestamp": str, "id": int, "source": str, "level": str, "message": str}],
          "count": int,
          "has_more": bool
        }
        ```

        ## Examples
            query(log_name="System", max_events=20, time_range_hours=1)
            query(log_name="Application", event_id=1000)

        Errors:
         - Returns success=false if pywin32 is not installed or log_name is invalid.
        """
        try:
            # Validate the channel BEFORE querying. win32evtlog.OpenEventLog is a
            # legacy API that silently falls back to the Application log for an
            # unknown channel name instead of raising, which made this tool return
            # `success: true` with events from a completely different log.
            available = await _available_channels()
            if available and log_name not in available:
                return fail_response(
                    f"Event log channel {log_name!r} does not exist.",
                    error=f"Unknown channel: {log_name}",
                    suggestions=[
                        "Use winops_evtlog/list to see valid channel names.",
                        "Common channels: Application, System, Security.",
                    ],
                    available_sample=sorted(available)[:15],
                )
            events = await asyncio.to_thread(_query_events_blocking, log_name, max_events, time_range_hours, event_id)
            return {
                "success": True,
                "log_name": log_name,
                "events": events,
                "count": len(events),
                "has_more": len(events) == max_events,
            }
        except ImportError:
            return fail_response("pywin32 not installed.", suggestions=["Run: uv pip install pywin32"])
        except Exception as e:
            return fail_response(
                f"Operation failed: {e}", suggestions=["Use winops_evtlog/list to see available log channels."]
            )

    @ns.tool(
        name="list",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def list_channels(ctx: Context | None = None) -> dict[str, Any]:
        """List all available Windows Event Log channels.

        ## Return Format
        ```json
        {"success": bool, "channels": [str], "count": int}
        ```

        ## Examples
            list()
        """
        try:
            raw = await _wevtutil("el")
            channels = raw.splitlines()
            return {"success": True, "channels": channels, "count": len(channels)}
        except Exception as e:
            return fail_response(f"Operation failed: {e}")

    @ns.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
        )
    )
    async def export(
        log_name: Annotated[str, Field(description="Log channel to export.")],
        output_path: Annotated[str, Field(description="Destination .evtx file path.")],
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """Export a Windows Event Log channel to an .evtx file.

        ## Return Format
        ```json
        {"success": bool, "log_name": str, "output_path": str}
        ```

        ## Examples
            export(log_name="System", output_path="D:\\\\logs\\\\system.evtx")
        """
        try:
            await _wevtutil("epl", log_name, output_path)
            return {"success": True, "log_name": log_name, "output_path": output_path}
        except Exception as e:
            return fail_response(
                f"Operation failed: {e}", suggestions=["Ensure output directory exists and you have write permission."]
            )

    @ns.tool(
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False)
    )
    async def clear(
        log_name: Annotated[str, Field(description="Log channel to clear.")],
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """Clear all events from a Windows Event Log channel. Requires Administrator.

        ## Return Format
        ```json
        {"success": bool, "cleared_log": str}
        ```

        ## Examples
            clear(log_name="Application")
        """
        try:
            import win32evtlog

            def _clear() -> None:
                # ClearEventLog(handle, backup_file): needs an open handle; None = no backup.
                handle = win32evtlog.OpenEventLog(None, log_name)
                try:
                    win32evtlog.ClearEventLog(handle, None)  # pyright: ignore[reportArgumentType]  # Win32 lpBackupFileName may be NULL
                finally:
                    win32evtlog.CloseEventLog(handle)

            await asyncio.to_thread(_clear)
            return {"success": True, "cleared_log": log_name}
        except ImportError:
            return fail_response("pywin32 not installed.")
        except Exception as e:
            return fail_response(f"Operation failed: {e}", suggestions=["Run as Administrator to clear Security log."])

    parent_mcp.mount(ns, namespace="winops_evtlog")
    logger.info("Mounted atomic tools: winops_evtlog/query, /list, /export, /clear")
