"""Partial fixes used to check that the verifier rejects them.

Usage: python3 qa/wrong_fixes.py FIXED_PACKAGE_DIR OUT_DIR

FIXED_PACKAGE_DIR is /app/auditchain after solution/solve.sh has run. For
each variant, OUT_DIR/<name>/auditchain is that package with one defect put
back (or, for always-ok, verify replaced by one that always prints OK).
"""

import shutil
import sys
from pathlib import Path

VARIANTS = {
    # Defect 1 left in: rotation restarts the chain at the genesis value and
    # verify accepts a chain that restarts in each segment.
    "keeps-chain-reset": {
        "shipper.py": [
            (
                "        # The chain continues across the boundary: prev_hash is kept.\n",
                "        self.prev_hash = GENESIS\n",
            )
        ],
        "verifier.py": [
            (
                "    for _number, path in segments:\n",
                "    for _number, path in segments:\n        head = GENESIS\n",
            )
        ],
    },
    # Defect 2 left in: verify never reads MANIFEST.json or anchors.log.
    "ignores-manifest-and-anchors": {
        "verifier.py": [
            ("    for entry in store.read_manifest(ledger):\n", "    for entry in []:\n"),
            ("    for seq, digest in store.read_anchors(ledger):\n", "    for seq, digest in []:\n"),
        ],
    },
    # Defect 3 left in: duplicate detection only covers the open segment.
    "segment-local-idempotency": {
        "shipper.py": [
            (
                "        # The chain continues across the boundary: prev_hash is kept.\n",
                "        self.seen = {}\n",
            ),
            (
                "            records = store.read_records(path)\n",
                "            records = store.read_records(path)\n            self.seen = {}\n",
            ),
        ],
    },
    # Defect 4 left in: events are stored and compared as received.
    "no-normalization": {
        "shipper.py": [("        event = normalize_event(raw)\n", "        event = dict(raw)\n")],
    },
    # Defect 5 left in: every hash is checked before any other condition.
    "hash-checks-first": {
        "verifier.py": [
            (
                "    for _number, path in segments:\n",
                "    for _number, path in segments:\n"
                "        for line in store.read_lines(path):\n"
                "            record = _parse(line)\n"
                "            if record is not None and record_hash(record) != record[\"hash\"]:\n"
                "                raise Tampered(record[\"seq\"], \"hash_mismatch\")\n"
                "    for _number, path in segments:\n",
            )
        ],
    },
    # The report compares the arguments as strings and echoes them unchanged.
    "report-raw-window": {
        "report.py": [
            ("    since, until = normalize_ts(since), normalize_ts(until)\n", ""),
        ],
    },
    # verify accepts records with extra fields.
    "no-malformed-check": {
        "verifier.py": [
            (
                "    if not isinstance(record, dict) or set(record) != FIELDS:\n",
                "    if not isinstance(record, dict) or not FIELDS <= set(record):\n",
            )
        ],
    },
    # verify that always prints OK.
    "always-ok": {
        "verifier.py": [
            (
                "    try:\n        total, segments, head = verify(Path(ledger_dir))\n",
                "    try:\n        raise Tampered(0, \"\")\n",
            ),
            (
                "        print(f\"TAMPERED seq={exc.seq} reason={exc.reason}\")\n        return EXIT_TAMPERED\n",
                "        segments = store.list_segments(Path(ledger_dir))\n"
                "        lines = [l for _, p in segments for l in store.read_lines(p)]\n"
                "        head = json.loads(lines[-1])[\"hash\"] if lines else GENESIS\n"
                "        print(f\"OK records={len(lines)} segments={len(segments)} head={head}\")\n"
                "        return 0\n",
            ),
        ],
    },
}


def main(source: str, out: str) -> None:
    for name, edits in VARIANTS.items():
        target = Path(out) / name / "auditchain"
        shutil.rmtree(target.parent, ignore_errors=True)
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        for filename, replacements in edits.items():
            path = target / filename
            text = path.read_text()
            for old, new in replacements:
                assert text.count(old) == 1, (name, filename, old)
                text = text.replace(old, new)
            path.write_text(text)
        print(name)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
