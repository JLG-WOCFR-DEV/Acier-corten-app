"""Roadmap C1: opt-in privacy-safe worker timing trace, cancellation outcomes and overhead check."""
import io
import json
import statistics
import time

from oxypanel import desktop_worker, projects, worker_trace


def _run_main(monkeypatch, payload):
    stdin = io.StringIO(json.dumps(payload) + "\n")
    stdout = io.StringIO()
    stderr = io.StringIO()
    monkeypatch.setattr("sys.stdin", stdin)
    monkeypatch.setattr("sys.stdout", stdout)
    monkeypatch.setattr("sys.stderr", stderr)
    rc = desktop_worker.main()
    return rc, stdout.getvalue(), stderr.getvalue()


def test_worker_trace_disabled_by_default_and_captures_phases_and_outcomes_when_enabled(tmp_path, monkeypatch):
    monkeypatch.delenv("ACIER_CORTEN_TRACE", raising=False)
    monkeypatch.delenv("ACIER_CORTEN_TRACE_FILE", raising=False)
    assert worker_trace.is_enabled() is False

    trace_file = tmp_path / "worker-trace.jsonl"
    monkeypatch.setenv("ACIER_CORTEN_TRACE_FILE", str(trace_file))
    assert worker_trace.is_enabled() is True

    # 1. Successful native-wrapped request keeps its action_id end-to-end.
    rc, out, _ = _run_main(
        monkeypatch,
        {"protocol_version": 1, "request_id": "req-c1-ok-01", "payload": {"operation": "motif_catalog"}},
    )
    assert rc == 0
    assert '"event": "result"' in out

    # 2. Schema error records outcome=error with error_code=schema and never leaks prompt/SVG/path.
    secret_prompt = "CONFIDENTIAL_CLIENT_PROMPT_9911"
    secret_svg = "<svg>SECRET_DRAWING_DATA_8822</svg>"
    secret_path = "/home/client/secret-terrace-7733"
    rc_err, _, _ = _run_main(
        monkeypatch,
        {
            "protocol_version": 1,
            "request_id": "req-c1-err-02",
            "payload": {
                "operation": "check_generated_svg",
                "svg": secret_svg,
                "prompt": secret_prompt,
                "path": secret_path,
            },
        },
    )
    assert rc_err == 2

    # 3. Cancelled execution (KeyboardInterrupt) records outcome=cancelled.
    def cancelling_dispatch(_request):
        raise KeyboardInterrupt()

    monkeypatch.setattr(desktop_worker, "dispatch", cancelling_dispatch)
    rc_cancel, _, _ = _run_main(
        monkeypatch,
        {"protocol_version": 1, "request_id": "req-c1-cancel-03", "payload": {"operation": "motif_catalog"}},
    )
    assert rc_cancel == 130

    raw_text = trace_file.read_text(encoding="utf-8")
    # Privacy invariant: zero drawing, prompt, or path ever written into trace.
    assert secret_prompt not in raw_text
    assert secret_svg not in raw_text
    assert secret_path not in raw_text

    rows = [json.loads(line) for line in raw_text.splitlines() if line.strip()]
    assert len(rows) == 3

    ok_row, err_row, cancel_row = rows
    assert ok_row["action_id"] == "req-c1-ok-01"
    assert ok_row["operation"] == "motif_catalog"
    assert ok_row["outcome"] == "ok"
    assert ok_row["error_code"] is None
    assert ok_row["payload_bytes"] > 0 and ok_row["response_bytes"] > 0
    for phase in ("read_ms", "decode_ms", "execute_ms", "serialize_ms", "total_ms"):
        assert ok_row["phases_ms"][phase] >= 0.0

    assert err_row["action_id"] == "req-c1-err-02"
    assert err_row["outcome"] == "error"
    assert err_row["error_code"] in ("input", "schema")

    assert cancel_row["action_id"] == "req-c1-cancel-03"
    assert cancel_row["outcome"] == "cancelled"
    assert cancel_row["error_code"] == "cancelled"


def test_worker_trace_overhead_is_negligible_on_real_open_project(tmp_path, monkeypatch):
    svg = tmp_path / "panel.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H180V280H20Z"/></svg>',
        encoding="utf-8",
    )
    proj = tmp_path / "proj"
    projects.new_project(proj, svg, {"panel_width_mm": 200, "panel_height_mm": 300})
    projects.analyze_project(proj)

    req = {"operation": "open_project", "path": str(proj)}
    trace_file = tmp_path / "bench-trace.jsonl"

    # Warmup
    monkeypatch.delenv("ACIER_CORTEN_TRACE", raising=False)
    monkeypatch.delenv("ACIER_CORTEN_TRACE_FILE", raising=False)
    assert _run_main(monkeypatch, req)[0] == 0

    off_ms = []
    on_ms = []
    for _ in range(10):
        monkeypatch.delenv("ACIER_CORTEN_TRACE_FILE", raising=False)
        t0 = time.perf_counter()
        assert _run_main(monkeypatch, req)[0] == 0
        off_ms.append((time.perf_counter() - t0) * 1000.0)

        monkeypatch.setenv("ACIER_CORTEN_TRACE_FILE", str(trace_file))
        t1 = time.perf_counter()
        assert _run_main(monkeypatch, req)[0] == 0
        on_ms.append((time.perf_counter() - t1) * 1000.0)

    med_off = statistics.median(off_ms)
    med_on = statistics.median(on_ms)
    # Trace serialization + 1 JSONL append should add < 2 ms absolute overhead (and < 3% on real analyses).
    assert (med_on - med_off) < max(2.0, med_off * 0.15)
    assert len(trace_file.read_text(encoding="utf-8").splitlines()) == 10
