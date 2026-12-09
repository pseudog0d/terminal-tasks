"""auditchain ship: append exported audit events to the ledger.

The tailer on each database host resends events it has not seen
acknowledged, so the same event can arrive more than once. A resend of an
event the ledger already holds is skipped; an event_id that comes back with
different content is a conflict and stops the run (docs/LEDGER.md, "ship").
"""

import hashlib
import json
import sys
from pathlib import Path

from . import store
from .canonical import EVENT_FIELDS, GENESIS

EXIT_CONFLICT = 3


class Conflict(Exception):
    def __init__(self, event_id: str):
        super().__init__(event_id)
        self.event_id = event_id


def _digest(record: dict) -> str:
    # Hash the record body directly instead of copying it through
    # canonical.record_hash: this runs once for every shipped event.
    body = json.dumps(record, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _fingerprint(event: dict) -> str:
    """What two copies of an event are compared on."""
    return json.dumps(event, sort_keys=True, separators=(",", ":"))


class Shipper:
    def __init__(self, ledger: Path):
        self.ledger = ledger
        self.segment_size = store.load_config(ledger)["segment_size"]
        self.manifest = store.read_manifest(ledger)
        self.segment = 1
        self.count = 0
        self.first_seq = 1
        self.seq = 0
        self.prev_hash = GENESIS
        self.seen = {}
        self._load_open_segment()

    def _load_open_segment(self) -> None:
        segments = store.list_segments(self.ledger)
        if not segments:
            return
        self.segment, path = segments[-1]
        records = store.read_records(path)
        self.count = len(records)
        for record in records:
            event = {key: record[key] for key in EVENT_FIELDS if key in record}
            self.seen[record["event_id"]] = _fingerprint(event)
        if records:
            self.first_seq = records[0]["seq"]
            self.seq = records[-1]["seq"]
            self.prev_hash = records[-1]["hash"]

    def _close_segment(self) -> None:
        self.manifest.append(
            {
                "file": store.segment_name(self.segment),
                "first_seq": self.first_seq,
                "last_seq": self.seq,
                "tail_hash": self.prev_hash,
            }
        )
        store.write_manifest(self.ledger, self.manifest)
        store.append_anchor(self.ledger, self.seq, self.prev_hash)

    def _open_next_segment(self) -> None:
        self.segment += 1
        self.count = 0
        self.first_seq = self.seq + 1
        self.seen = {}
        self.prev_hash = GENESIS

    def ship(self, event: dict) -> bool:
        """Append one event; False when it is a resend already in the ledger."""
        event_id = event["event_id"]
        fingerprint = _fingerprint(event)
        if event_id in self.seen:
            if self.seen[event_id] != fingerprint:
                raise Conflict(event_id)
            return False
        if self.count == self.segment_size:
            self._open_next_segment()
        record = dict(event)
        record["seq"] = self.seq + 1
        record["prev_hash"] = self.prev_hash
        record["hash"] = _digest(record)
        store.append_record(self.ledger / store.segment_name(self.segment), record)
        self.seq = record["seq"]
        self.prev_hash = record["hash"]
        self.count += 1
        self.seen[event_id] = fingerprint
        if self.count == self.segment_size:
            self._close_segment()
        return True


def read_events(path: str):
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise store.LedgerError(f"{path}:{number}: not valid JSON: {exc}") from None
            if not isinstance(event, dict) or "event_id" not in event:
                raise store.LedgerError(f"{path}:{number}: not an audit event")
            yield event


def run(input_path: str, ledger_dir: str) -> int:
    shipper = Shipper(Path(ledger_dir))
    shipped = skipped = 0
    for event in read_events(input_path):
        try:
            if shipper.ship(event):
                shipped += 1
            else:
                skipped += 1
        except Conflict as exc:
            print(f"CONFLICT event_id={exc.event_id}", file=sys.stderr)
            return EXIT_CONFLICT
    print(f"shipped={shipped} skipped={skipped}")
    return 0
