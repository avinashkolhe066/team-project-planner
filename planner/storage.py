import json
import os
import tempfile
import threading
from pathlib import Path

COLLECTIONS = ("users", "teams", "boards", "tasks")


class Store:
    """Append-only JSON-lines store. Each collection is a dict {id: record} in memory.

    db/<name>.jsonl holds one line per change: {"id": ..., "data": {...}}. Writing a change
    appends one line (cost does not grow with data size). On startup the lines are replayed
    (the last line for an id wins) and the file is compacted if it has stale or broken lines.
    """

    def __init__(self, db_dir):
        self.db_dir = Path(db_dir)
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._data = {name: self._load(name) for name in COLLECTIONS}

    def _path(self, name):
        return self.db_dir / f"{name}.jsonl"

    def _load(self, name):
        records, lines, clean = {}, 0, True
        try:
            with open(self._path(name), encoding="utf-8") as f:
                for line in f:
                    lines += 1
                    try:
                        entry = json.loads(line)
                        records[entry["id"]] = entry["data"]
                    except (ValueError, KeyError, TypeError):
                        clean = False  # half-written line after a crash: skip it
                    else:
                        clean = line.endswith("\n")
        except FileNotFoundError:
            return records
        if not clean or lines > len(records):
            self._compact(name, records)
        return records

    def _compact(self, name, records):
        """Rewrite the file with one line per record (atomic: temp file + rename)."""
        fd, tmp = tempfile.mkstemp(dir=self.db_dir, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for record_id, data in records.items():
                f.write(self._line(record_id, data))
        os.replace(tmp, self._path(name))

    @staticmethod
    def _line(record_id, data):
        return json.dumps({"id": record_id, "data": data}) + "\n"

    def __getitem__(self, name):
        return self._data[name]

    def save(self, name, record_id):
        """Persist the current state of one record."""
        with open(self._path(name), "a", encoding="utf-8") as f:
            f.write(self._line(record_id, self._data[name][record_id]))