"""Append-only audit trail. Each record holds the SHA-256 of the previous record, so any edit, deletion or
reordering is detected by verify()."""

import getpass
import hashlib
import json
import os
import socket
import threading
from datetime import datetime, timezone

GENESIS = "0" * 64


def _canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


class AuditLog:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._last = GENESIS
        self._seq = 0
        self._lock = threading.Lock()        # the window and the assistant's worker thread both write records
        if os.path.exists(path):
            ok, msg, last, seq = _scan(path)
            if not ok:
                raise ValueError(f"The audit trail {path} fails verification: {msg}")
            self._last, self._seq = last, seq

    def record(self, event, details=None, actor=None):
        with self._lock:
            return self._record(event, details, actor)

    def _record(self, event, details, actor):
        rec = {"seq": self._seq + 1, "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
               "event": event, "actor": actor or _user(), "computer": socket.gethostname(),
               "details": details or {}, "prev": self._last}
        rec["hash"] = hashlib.sha256(_canon(rec).encode()).hexdigest()
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(_canon(rec) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self._last, self._seq = rec["hash"], rec["seq"]
        return rec

    def verify(self):
        ok, msg, _, _ = _scan(self.path)
        return ok, msg


def _user():
    try:
        return getpass.getuser()
    except Exception:                                    # noqa: BLE001
        return "unknown"


def _scan(path):
    prev, seq = GENESIS, 0
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                return False, f"line {n} is not valid JSON", prev, seq
            h = rec.pop("hash", None)
            if rec.get("prev") != prev:
                return False, f"record {n} does not follow record {n - 1} (deleted or reordered)", prev, seq
            if hashlib.sha256(_canon(rec).encode()).hexdigest() != h:
                return False, f"record {n} was altered", prev, seq
            if rec.get("seq") != seq + 1:
                return False, f"record {n} has sequence {rec.get('seq')}, expected {seq + 1}", prev, seq
            prev, seq = h, rec["seq"]
    return True, f"{seq} records, chain intact", prev, seq
