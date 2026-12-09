"""Build environment/app/data/ from the grader's generator and reference.

Run from the task directory: python3 qa/build_app_data.py
The output is committed; the seeds here differ from every seed in tests/.
"""

import json
import random
import shutil
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TASK / "tests"))

import gen_data as gen  # noqa: E402
import reference as ref  # noqa: E402

DATA = TASK / "environment" / "app" / "data"
SIZE = 50
RESEND = 40


def db1_day():
    """db1 events for 2026-11-30 and the batch split around the 01:00 blip."""
    alice_ts = gen.us_of("2026-11-30T01:00:07.412093Z")
    for seed in range(301, 400):
        rng = random.Random(seed)
        events = gen.make_events(
            rng, "db1", gen.us_of("2026-11-30T00:30:00Z"), 66,
            pinned=[("alice", alice_ts)], first_number=4100,
        )
        i = next(n for n, e in enumerate(events) if e["ts"] == gen.stored(alice_ts))
        boundary = (i // SIZE + 1) * SIZE  # first rotation after alice's login
        cut = boundary + 6  # the blip: batch 1 ends six records into the next segment
        resent = events[cut - RESEND : boundary]
        users = {e["db_user"] for e in resent if e["kind"] == "login"}
        if (
            cut - RESEND <= i
            and len(events) >= 7 * SIZE - 30
            and len(events) < 7 * SIZE
            and "alice" in users
            and len(users - {"alice"}) == 2
        ):
            return rng, events, cut
    raise SystemExit("no seed fits the AUD-419 story")


def main():
    shutil.rmtree(DATA, ignore_errors=True)
    exports = DATA / "exports"
    ledgers = DATA / "ledgers"
    exports.mkdir(parents=True)

    rng, db1, cut = db1_day()
    lines = [gen.render(rng, e) for e in db1[:cut]]
    lines += [gen.render(rng, e, resend=True) for e in db1[cut - RESEND : cut]]
    lines += [gen.render(rng, e) for e in db1[cut:]]
    (exports / "db1-2026-11-30.jsonl").write_text("".join(l + "\n" for l in lines), encoding="utf-8")

    rng2 = random.Random(9902)
    db2 = gen.make_events(rng2, "db2", gen.us_of("2026-11-30T09:00:00+01:00"), 30, first_number=1)
    third = len(db2) // 3
    sizes = [third, third, len(db2) - 2 * third]
    db2_lines = [l for batch in gen.batches(rng2, db2, sizes, [35, 20]) for l in batch]
    (exports / "db2-staging-2026-11-30.jsonl").write_text(
        "".join(l + "\n" for l in db2_lines), encoding="utf-8"
    )

    # The ledger copies are what the current (unfixed) shipper writes, as on
    # the staging host; the drills tamper with copies of it.
    staging = ledgers / "staging"
    staging.mkdir(parents=True)
    (staging / "config.json").write_bytes(ref.canonical({"segment_size": SIZE}) + b"\n")
    sys.path.insert(0, str(TASK / "environment" / "app"))
    from auditchain import shipper  # the shipped code, defects included

    assert shipper.run(str(exports / "db1-2026-11-30.jsonl"), str(staging)) == 0
    print("staging segments", len(ref.segments(staging)))

    truncated = ledgers / "drill-truncated-segment-3"
    shutil.copytree(staging, truncated)
    path = truncated / ref.segment_name(3)
    path.write_text("".join(l + "\n" for l in ref.lines_of(path)[:-6]), encoding="utf-8")

    dropped = ledgers / "drill-dropped-segment-2"
    shutil.copytree(staging, dropped)
    (dropped / ref.segment_name(2)).unlink()

    # The red team edits three statements in segment 4 and recomputes the
    # chain from the first edit onwards, the way the current code links it.
    redteam = ledgers / "redteam-rewritten"
    shutil.copytree(staging, redteam)
    path = redteam / ref.segment_name(4)
    records = [json.loads(l) for l in ref.lines_of(path)]
    for index in (12, 20, 31):
        records[index]["statement"] = "SELECT 1"
    for index in range(12, len(records)):
        if index > 12:
            records[index]["prev_hash"] = records[index - 1]["hash"]
        records[index]["hash"] = ref.record_hash(records[index])
    path.write_bytes(b"".join(ref.canonical(r) + b"\n" for r in records))

    for ledger in sorted(ledgers.iterdir()):
        print(ledger.name, ref.verify(ledger)[1].strip())
    print("db1 events", len(db1), "lines", len(lines), "db2 lines", len(db2_lines))


if __name__ == "__main__":
    main()
