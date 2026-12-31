"""JSON line events on stdout: the only thing the native shell reads from a worker."""

import json


def emit(event, data):
    encoded = json.dumps({"event": event, "data": data}, ensure_ascii=False, allow_nan=False)
    print(encoded, flush=True)
    return len(encoded.encode("utf-8"))
