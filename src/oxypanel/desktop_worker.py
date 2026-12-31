"""One structured request on stdin; JSON line events on stdout. No HTTP server."""

import json
import os
import sys
import time
import traceback
from .model import InputError
from .worker_events import emit
from .operation_registry import is_announced, registered_handler


def _guard_mutation(request):
    from .worker_execution import MUTATIONS

    if request.get("operation") in MUTATIONS and isinstance(request.get("path"), str):
        from .worker_commands import guard
        from .journal_recovery import guard as guard_repair

        guard_repair(request["path"])
        guard(request["path"])


def dispatch(request):
    if not isinstance(request, dict):
        raise InputError("Requête JSON objet requise", code="schema")
    operation = request.get("operation")
    if not isinstance(operation, str) or not operation:
        raise InputError("Opération texte requise", code="schema")
    _guard_mutation(request)
    if is_announced(operation):
        emit("progress", {"stage": operation, "message": "Traitement : " + str(operation)})
    declared = registered_handler(operation)
    if declared:
        return declared(request)
    raise InputError("Commande worker inconnue", code="schema")


def _operation(request):
    value = request.get("operation") if isinstance(request, dict) else None
    return value if isinstance(value, str) else None


def _report_error(exc, request, *, internal=False):
    # Trace locations only: exception messages, source lines and locals can contain
    # request data or secrets. They are never copied into the debug trace.
    message = "Erreur interne du worker. Consultez le journal de débogage puis réessayez." if internal else str(exc)
    payload = {"message": message, "operation": _operation(request)}
    code = "internal" if internal else getattr(exc, "code", None)
    if not code and isinstance(exc, FileNotFoundError):
        code = "file_missing"
    if not code and isinstance(exc, PermissionError):
        code = "permission_denied"
    if not code and isinstance(exc, json.JSONDecodeError):
        code = "schema"
    if code:
        payload["code"] = code
    print("Worker error: " + ("internal" if internal else code or "input"), file=sys.stderr, flush=True)
    if os.environ.get("ACIER_CORTEN_DEBUG", "").lower() not in ("", "0", "false"):
        print(f"Worker traceback ({type(exc).__name__}, messages and locals omitted):", file=sys.stderr)
        for frame in traceback.extract_tb(exc.__traceback__):
            print(f"  {os.path.basename(frame.filename)}:{frame.lineno} in {frame.name}", file=sys.stderr)
    emit("error", payload)
    return 2


# Modules most requests need. A worker prepared ahead of time by the native shell
# imports them while it waits for its single request, so the action does not pay
# for them. The request itself, its isolation and its process stay unchanged.
PRELOADED = ("worker_execution", "worker_commands", "geometry", "flatness", "svg", "view3d",
             "cutting_workflow", "review_context", "motif_catalog")
# Loaded on use by svg.py and dxf.py: last, because reading a project needs neither.
PRELOADED_LIBRARIES = ("svgpathtools", "ezdxf.path")


def _request_waiting():
    import select

    try:
        return bool(select.select([sys.stdin], [], [], 0)[0])
    except (OSError, ValueError):
        return False


def preload():
    import importlib

    for name in (*(f"{__package__}.{name}" for name in PRELOADED), *PRELOADED_LIBRARIES):
        # A request that is already there loads what it needs itself, and only that.
        if _request_waiting():
            return
        try:
            importlib.import_module(name)
        except Exception:
            # The same import fails again inside the request, where it is reported.
            pass


MAX_REQUEST_BYTES = 2 * 1024 * 1024


def main():
    request = {}
    preloaded = os.environ.get("ACIER_CORTEN_PRELOAD") == "1"
    if preloaded:
        preload()
    from . import worker_trace

    tracing = worker_trace.is_enabled()
    t0 = time.perf_counter() if tracing else 0.0
    read_ms = decode_ms = execute_ms = serialize_ms = 0.0
    payload_bytes = response_bytes = 0
    identifier = None
    try:
        t_read = time.perf_counter() if tracing else 0.0
        line = sys.stdin.readline(MAX_REQUEST_BYTES + 1)
        payload_bytes = len(line.encode("utf-8"))
        if tracing:
            read_ms = (time.perf_counter() - t_read) * 1000.0
        if payload_bytes > MAX_REQUEST_BYTES:
            raise InputError("Requête trop volumineuse (2 Mio maximum).", code="schema")
        t_dec = time.perf_counter() if tracing else 0.0
        request = json.loads(line)
        if not isinstance(request, dict):
            raise InputError("Requête JSON objet requise", code="schema")
        from .worker_execution import unwrap
        from .worker_commands import run

        native_input = request
        request, identifier = unwrap(native_input)
        expected = native_input.get("expected_context") if identifier is not None else None
        if tracing:
            decode_ms = (time.perf_counter() - t_dec) * 1000.0
        t_exec = time.perf_counter() if tracing else 0.0
        result = run(request, identifier, expected, dispatch, progress=lambda data: emit("progress", data))
        if tracing:
            execute_ms = (time.perf_counter() - t_exec) * 1000.0
        t_ser = time.perf_counter() if tracing else 0.0
        response_bytes = emit("result", result)
        if tracing:
            serialize_ms = (time.perf_counter() - t_ser) * 1000.0
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="ok",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return 0
    except KeyboardInterrupt:
        print("Worker error: Opération annulée", file=sys.stderr, flush=True)
        response_bytes = emit("error", {"message": "Opération annulée", "code": "cancelled", "operation": _operation(request)})
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="cancelled",
                error_code="cancelled",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": (time.perf_counter() - t0) * 1000.0 - read_ms - decode_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return 130
    except (ValueError, OSError) as exc:
        code = getattr(exc, "code", None)
        rc = _report_error(exc, request)
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="error",
                error_code=code or "input",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return rc
    except Exception as exc:
        rc = _report_error(exc, request, internal=True)
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="error",
                error_code="internal",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return rc


if __name__ == "__main__":
    raise SystemExit(main())
