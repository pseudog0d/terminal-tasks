# Audit ledger format

The audit ledger holds PostgreSQL audit events (pgaudit session and
statement records) in an append-only, hash-chained form. Compliance relies
on it to show that no audit record was changed, removed, reordered or
inserted after it was written. This document is the contract for the ledger
directory and for the three `auditchain` commands. Where the code and this
document disagree, this document is right.

## Events

The tailer on each database host exports one JSON object per line. The
event fields are:

| Field | Type | Meaning |
|---|---|---|
| `event_id` | string | Unique per event across all hosts, for example `db1-0004211`. |
| `ts` | string | When PostgreSQL logged the event, ISO 8601 with a UTC offset or `Z`. |
| `host` | string | The database host, `db1` or `db2`. |
| `db_user` | string | The PostgreSQL role. |
| `session_id` | string | The PostgreSQL session id. |
| `kind` | string | `login`, `statement` or `logout`. |
| `statement` | string or null | The SQL text for `statement` events; null for `login` and `logout`. |

An exported object may omit `statement`; a missing `statement` is null. Any
key not in the table above is not part of the event and is dropped.

The normalized event is the object with exactly these seven fields, `ts`
written in its stored form (below) and `statement` present.

## Timestamps

`ts` is stored as UTC with exactly six fractional digits and a trailing `Z`:
`YYYY-MM-DDTHH:MM:SS.ffffffZ`. An exported `2026-11-30T02:00:03.12+01:00`
is stored as `2026-11-30T01:00:03.120000Z`. Two timestamps that name the same
instant have the same stored form.

## Canonical serialization

The canonical serialization of a JSON object is the UTF-8 encoding of the
text that Python produces with

    json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

that is: keys sorted, no whitespace between tokens, and characters outside
ASCII written as themselves (UTF-8), not as `\u` escapes.

## Records

A record is a normalized event plus three fields:

| Field | Type | Meaning |
|---|---|---|
| `seq` | integer | Position in the ledger: 1 for the first record, then 2, 3, ... with no gaps. |
| `prev_hash` | string | `hash` of the record with the previous `seq`; for `seq` 1 it is 64 zeros (the genesis value). |
| `hash` | string | Lowercase hex SHA-256 of the canonical serialization of the record without its `hash` field. |

A record has exactly these ten fields. The chain runs through the whole
ledger: the first record of a segment links to the last record of the
segment before it, never to the genesis value.

## Ledger directory

| File | Contents |
|---|---|
| `config.json` | `{"segment_size": N}`, created by operations. N is a positive integer. |
| `segment-000001.jsonl`, `segment-000002.jsonl`, ... | The records in `seq` order, one per line: the canonical serialization of the record followed by `\n`. Numbers are six digits and start at 1. |
| `MANIFEST.json` | The closed segments (below). |
| `anchors.log` | One line per closed segment (below). |

A segment holds at most `segment_size` records. A segment is closed as soon
as it holds `segment_size` records; the next record starts the next segment
file. The last segment may hold fewer records and is then still open; a
ledger whose last segment is full has no open segment.

When a segment closes, two things are written before anything else happens:

- `MANIFEST.json` is rewritten as the canonical serialization of
  `{"segments": [...]}` followed by `\n`, where the list has one entry per
  closed segment, in segment order:
  `{"file": "segment-000003.jsonl", "first_seq": 101, "last_seq": 150, "tail_hash": "<hash of record 150>"}`.
- The line `<last_seq> <tail_hash>` (one space, then `\n`) is appended to
  `anchors.log`. Operations copies each new line to write-once storage, so
  anchors are the part of the ledger an insider with write access to the
  ledger host cannot rewrite.

A ledger with no closed segment has no `MANIFEST.json` and no `anchors.log`;
readers treat a missing file as an empty list.

## ship

    auditchain ship --input EVENTS.jsonl --ledger DIR

Reads the exporter output one line at a time (blank lines are ignored) and
appends each event as a record to the ledger in `DIR`, which must hold
`config.json`. Each event is normalized first. Then:

- if no record in the ledger, in any segment, has its `event_id`, it is
  appended with the next `seq`;
- if a record with that `event_id` exists and its normalized event is equal
  to this one, the event is a resend and is skipped;
- if a record with that `event_id` exists and its normalized event differs,
  `ship` writes `CONFLICT event_id=<event_id>` on a line to standard error
  and exits with status 3. Records appended earlier in the same run stay in
  the ledger; no later line of the input is read.

Events appended earlier in the same run count as part of the ledger. On
success `ship` prints `shipped=<appended> skipped=<resends>` and exits 0.

## verify

    auditchain verify --ledger DIR

Prints exactly one line and exits:

- `OK records=<n> segments=<m> head=<hash>` with status 0, where `n` is the
  number of records, `m` the number of segment files and `hash` the `hash` of
  the last record (64 zeros for an empty ledger);
- `TAMPERED seq=<s> reason=<reason>` with status 2.

`verify` reads the segment files in segment order and numbers their lines
1, 2, 3, ... across the whole ledger. A line's number is the `seq` it must
carry. For line number `s`, these conditions are tested in this order, and
the first one that holds is the result for `s`:

1. `malformed`: the line is not a JSON object with exactly the ten record
   fields, or its `seq` is not an integer.
2. `hash_mismatch`: its `hash` is not the hash of the record (see Records).
3. `gap`: its `seq` is greater than `s`.
4. `duplicate`: its `seq` is less than `s`, or a line with a lower number
   has the same `event_id`.
5. `chain_break`: its `prev_hash` is not the `hash` of line `s - 1` (the
   genesis value when `s` is 1).
6. `manifest_mismatch`: a `MANIFEST.json` entry has `last_seq` equal to `s`
   and a `tail_hash` different from this record's `hash`.
7. `anchor_mismatch`: an `anchors.log` line has `s` as its seq and a hash
   different from this record's `hash`.

If the manifest or the anchors name a `seq` beyond the last line, the
missing line right after the last line fails with `gap` (for a ledger of 140
lines whose manifest ends at 150, the result for 141 is `gap`).

The output is `TAMPERED` for the lowest `s` that fails, with the reason that
condition gives. These are the only checks: records after the last anchor
are protected by the chain alone, and `verify` does not need `config.json`.

## report

    auditchain report --ledger DIR --since TS --until TS

Counts `login` records per `db_user` whose `ts` is at or after `--since` and
before `--until`. Both arguments are ISO 8601 timestamps with a UTC offset
or `Z` and are compared as instants. Prints the canonical serialization of

    {"logins": {"<db_user>": <count>, ...}, "since": "<since>", "until": "<until>"}

followed by `\n`, with `since` and `until` in the stored timestamp form.
Users with no login in the window are not listed. `report` counts the
records in the ledger as they are; it does not verify the ledger first.
