"""Roadmap C1: opt-in, privacy-safe local timing traces for the Python worker.

Disabled by default (zero overhead outside diagnostic mode). Enabled only when
ACIER_CORTEN_TRACE=1 or ACIER_CORTEN_TRACE_FILE=/path/to/trace.jsonl is set.
Never records drawings, SVGs, WKT, prompts, paths, or raw error messages.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import uuid

_OP_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_CODE_RE = re.compile(r"^[a-z0-9_]{1,64}$")


def is_enabled():
    flag = os.environ.get("ACIER_CORTEN_TRACE", "").strip().lower()
    if flag not in ("", "0", "false"):
        return True
    return bool(os.environ.get("ACIER_CORTEN_TRACE_FILE", "").strip())


def sanitize_operation(value):
    return value if isinstance(value, str) and _OP_RE.fullmatch(value) else "unknown"


def sanitize_action_id(value):
    if isinstance(value, str) and _ID_RE.fullmatch(value):
        return value
    return "act-" + uuid.uuid4().hex[:12]


def sanitize_error_code(value):
    return value if isinstance(value, str) and _CODE_RE.fullmatch(value) else None


def record(
    *,
    action_id,
    operation,
    outcome,
    phases_ms,
    payload_bytes=0,
    response_bytes=0,
    preloaded=False,
    error_code=None,
):
    """Append a single sanitized JSONL trace line to ACIER_CORTEN_TRACE_FILE or stderr."""
    if not is_enabled():
        return None
    entry = {
        "schema_version": 1,
        "kind": "WorkerTrace",
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "action_id": sanitize_action_id(action_id),
        "operation": sanitize_operation(operation),
        "outcome": outcome if outcome in ("ok", "cancelled", "error") else "error",
        "error_code": sanitize_error_code(error_code),
        "preloaded": bool(preloaded),
        "payload_bytes": max(0, int(payload_bytes)),
        "response_bytes": max(0, int(response_bytes)),
        "phases_ms": {
            "read_ms": round(max(0.0, float(phases_ms.get("read_ms", 0.0))), 3),
            "decode_ms": round(max(0.0, float(phases_ms.get("decode_ms", 0.0))), 3),
            "execute_ms": round(max(0.0, float(phases_ms.get("execute_ms", 0.0))), 3),
            "serialize_ms": round(max(0.0, float(phases_ms.get("serialize_ms", 0.0))), 3),
            "total_ms": round(max(0.0, float(phases_ms.get("total_ms", 0.0))), 3),
        },
    }
    line = json.dumps(entry, ensure_ascii=False, allow_nan=False)
    trace_file = os.environ.get("ACIER_CORTEN_TRACE_FILE", "").strip()
    if trace_file:
        try:
            target = Path(trace_file)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            pass
    else:
        print("Worker trace: " + line, file=sys.stderr, flush=True)
    return entry
