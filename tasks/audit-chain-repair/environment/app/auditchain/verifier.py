"""auditchain verify: check a ledger for tampering.

Prints one line, "OK ..." or "TAMPERED ...", in the grammar given in
docs/LEDGER.md ("verify").
"""

from pathlib import Path

from . import store
from .canonical import GENESIS, record_hash

EXIT_TAMPERED = 2


class Tampered(Exception):
    def __init__(self, seq: int, reason: str):
        super().__init__(f"seq={seq} reason={reason}")
        self.seq = seq
        self.reason = reason


def _check_hashes(records: list) -> None:
    for record in records:
        if record_hash(record) != record.get("hash"):
            raise Tampered(record["seq"], "hash_mismatch")


def _check_chain(records: list) -> str:
    """Sequence numbers, event ids and prev_hash links within one segment."""
    expected = records[0]["seq"]
    prev_hash = GENESIS
    event_ids = set()
    for record in records:
        if record["seq"] > expected:
            raise Tampered(expected, "gap")
        if record["seq"] < expected or record["event_id"] in event_ids:
            raise Tampered(expected, "duplicate")
        if record["prev_hash"] != prev_hash:
            raise Tampered(expected, "chain_break")
        event_ids.add(record["event_id"])
        prev_hash = record["hash"]
        expected += 1
    return prev_hash


def verify(ledger: Path) -> tuple:
    """(records, segments, head) for an intact ledger; raises Tampered."""
    segments = store.list_segments(ledger)
    total = 0
    head = GENESIS
    for _number, path in segments:
        records = store.read_records(path)
        if not records:
            continue
        _check_hashes(records)
        head = _check_chain(records)
        total += len(records)
    return total, len(segments), head


def run(ledger_dir: str) -> int:
    try:
        total, segments, head = verify(Path(ledger_dir))
    except Tampered as exc:
        print(f"TAMPERED seq={exc.seq} reason={exc.reason}")
        return EXIT_TAMPERED
    print(f"OK records={total} segments={segments} head={head}")
    return 0
