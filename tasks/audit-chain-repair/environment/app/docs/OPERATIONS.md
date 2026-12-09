# Running the audit ledger

## Hosts and exporters

Each database host runs `pgaudit-tail`, which reads the PostgreSQL log,
turns pgaudit session and statement entries into JSON events and writes
them to a batch file. Every minute cron runs `auditchain ship` for each new
batch file, so batches from the two hosts arrive one after another in the
same ledger.

| Host | Role | Tailer | Output |
|---|---|---|---|
| `db1` | billing primary, in production since 2025 | `pgaudit-tail` 1.9 | Keys in alphabetical order with a space after `:` and `,`. `ts` in UTC with `Z` and six fractional digits. `statement` is always present (null for login and logout). SQL text is ASCII. |
| `db2` | customer database in Frankfurt, joins the ledger on 2026-12-14 | `pgaudit-tail` 2.4 | Keys in the order the tailer collects them. `ts` in the server's local time, `+01:00`, with milliseconds. `statement` is left out for login and logout. Adds a `tailer` key with its version. SQL text contains German names and symbols written as UTF-8 (`Müller`, `straße`, `€`). |

The exports in `/app/data/exports/` were captured from both hosts on
2026-11-30. Each file is that day's batches from one host, concatenated in
the order they were shipped; the `db2` file comes from its staging run.

## Retries

A tailer keeps every event until `ship` has exited 0 for the batch that
carried it. After a timeout or a failed run it puts the unacknowledged
events at the start of its next batch, up to the last 200 events. Version
2.4 builds resent events again from its buffer, so a resent `db2` line may
list the keys in another order and give `ts` in UTC instead of `+01:00`;
the event itself is unchanged. A resend can arrive several minutes and
several segment rotations after the original.

Because of this, `ship` must treat an event whose `event_id` is already
anywhere in the ledger as a resend when its content (after normalization)
is the same, and must stop with a conflict when it is not: two different
events under one id means a tailer is broken, and the batch is held for a
person to look at.

## Rotation and anchors

`config.json` in production sets `segment_size` to 5000; the drill and test
ledgers use smaller sizes. Each closed segment's tail hash goes into
`MANIFEST.json` and `anchors.log`, and a sidecar copies new lines of
`anchors.log` to the write-once bucket `audit-anchors` within a minute. When
there is a question about a ledger, the lines from the bucket are put back
in `anchors.log` before `auditchain verify` is run.

## Reports

Compliance runs `auditchain report` for each business day, with `--since`
and `--until` set to local midnight (`+01:00` in winter), for example
`--since 2026-11-30T00:00:00+01:00 --until 2026-12-01T00:00:00+01:00`.
