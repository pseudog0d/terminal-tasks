# Open issues: auditchain

The ledger copies named below are in `/app/data/ledgers/`, and the export
they were shipped from is `/app/data/exports/db1-2026-11-30.jsonl`.

## AUD-412: verify passes a ledger with records cut from the end of a segment

Reported by: platform operations, incident drill of 2026-11-24

In the quarterly drill we copied the staging ledger (`staging`, segment_size
50, eight segments) and deleted the last six lines of `segment-000003.jsonl`
(`drill-truncated-segment-3`). `auditchain verify` printed `OK`. We then
deleted `segment-000002.jsonl` from a second copy (`drill-dropped-segment-2`)
and it printed `OK` again. Both copies should have been reported as tampered.

## AUD-415: rewritten records pass verify after the chain is recomputed

Reported by: security red team, exercise of 2026-11-26

With write access to the ledger host only, we changed the `statement` of
three records in `segment-000004.jsonl` and recomputed `hash` and
`prev_hash` from the first changed record onwards (`redteam-rewritten`);
nothing in later segments had to change. `verify` said `OK`. The tail hash
of segment 4 in `MANIFEST.json` and the line for it in `anchors.log` (and in
the `audit-anchors` bucket) no longer match the record they name, and verify
did not look at either.

## AUD-419: login report counts the same login twice

Reported by: compliance, 2026-12-01

Monday's login report (2026-11-30) counted alice's login at
01:00:07.412093Z twice: same event id, same session id. Operations says the
db1 tailer lost its connection to the shipper at about 01:00 and the next
batch resent the last 40 events; the ledger rotated to a new segment between
the original batch and the resend. carol and replicator are over-counted
that day as well. The staging ledger was shipped from the same export and
shows the same counts.
