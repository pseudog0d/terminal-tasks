# Why two db2 rows count as one login

Row 23 omits `statement`. Row 58 resends the same login in UTC with `statement: null`.
The ledger ignores `tailer`, but changing the session under the same event ID is a conflict.
Run from the task directory: `PYTHONPATH=tests python3.12 -B -m doctest -v qa/db2-resend.md`.

    >>> import json
    >>> from itertools import islice
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> import reference
    >>> with open("environment/app/data/exports/db2-staging-2026-11-30.jsonl", encoding="utf-8") as f:
    ...     rows = [line for n, line in enumerate(islice(f, 58), 1) if n in (23, 58)]
    >>> first, resend = map(json.loads, rows)
    >>> first["ts"], "statement" in first, resend["ts"], resend["statement"]
    ('2026-11-30T09:05:39.437+01:00', False, '2026-11-30T08:05:39.437Z', None)
    >>> event = reference.normalize(first)
    >>> first != resend and event == reference.normalize(resend)
    True
    >>> event["event_id"], event["ts"], event["statement"], "tailer" in event
    ('db2-0000023', '2026-11-30T08:05:39.437000Z', None, False)
    >>> with TemporaryDirectory() as tmp:
    ...     ledger = Path(tmp)
    ...     reference.write_ledger(ledger, segment_size=10, records=[])
    ...     reference.ship(ledger, rows)
    ...     reference.ship(ledger, [json.dumps(resend | {"session_id": "other"})])
    (0, 'shipped=1 skipped=1\n', '')
    (3, '', 'CONFLICT event_id=db2-0000023')
