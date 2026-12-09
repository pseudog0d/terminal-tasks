# Validation record: audit-chain-repair

Date: 2026-12-09. Host: macOS arm64, Docker Desktop. All runs are local; nothing was pushed or
published.

## Harbor version

- Runs: `harbor==0.23.1.dev202609170426` (the version Terminal-Bench main pins), invoked as
  `uvx --prerelease allow --from 'harbor==0.23.1.dev202609170426' harbor ...`. It supports
  `[verifier] environment_mode = "separate"`.
- Lint: that version has no `harbor lint` command, so lint ran with `harbor==0.28.0` (the newest
  release on PyPI on this date) and Terminal-Bench's own rules from
  `terminal-bench/scripts/lint/rules`, loaded through `terminal-bench/tasks/dataset.toml`.

## Oracle and nop (final tree)

Command: `harbor run -p tasks/audit-chain-repair --agent <agent> -o /tmp/acr-jobs --job-name <name> -y`
from `showcase/terminal-tasks/`.

| Job | Agent | Reward | Tests | Runtime |
|---|---|---|---|---|
| final-oracle-1 | oracle | 1.0 | 27 passed | 31 s |
| final-oracle-2 | oracle | 1.0 | 27 passed | 29 s |
| final-nop-1 | nop | 0.0 | 25 failed, 2 passed | 29 s |

Each trial wrote `reward.txt` and a CTRF report (`ctrf.json`) whose summary matches the pytest
result (27 tests; for nop 2 passed, 25 failed). The two tests nop passes are `verify` on an
empty ledger and on a ledger with one edited field, which the shipped code already handles.
Harbor's artifact manifest shows `/app/auditchain` collected with status `ok`. Earlier runs of the
same tests (`oracle-1`, `oracle-2`, `nop-1`, before a one-sentence instruction edit) gave the
same rewards.

## Wrong fixes

Each variant is the oracle's fixed package with one defect put back (`qa/wrong_fixes.py`), run
through Harbor as the oracle of a copy of the task whose `solution/solve.sh` copies the variant
over `/app/auditchain`. The copies' `tests/` and `environment/` are byte-identical to the final
tree.

| Variant | What is left unfixed | Reward | Tests failed | Failing tests |
|---|---|---|---|---|
| keeps-chain-reset | Rotation restarts the chain at the genesis hash, and verify restarts its chain check in each segment (defect 1). | 0.0 | 24 of 27 | all `ship` tests, intact ledgers, most tamper cases |
| ignores-manifest-and-anchors | verify never reads `MANIFEST.json` or `anchors.log` (defect 2). | 0.0 | 3 of 27 | range-rewritten-rehashed, range-and-manifest-rewritten, last-segment-dropped-manifest-fixed |
| segment-local-idempotency | Known event ids are forgotten at each rotation and only the last segment is read at start-up (defect 3). | 0.0 | 5 of 27 | all four `ship` tests, report-counts-each-login-once |
| no-normalization | Events are stored, hashed and compared as received (defect 4). | 0.0 | 4 of 27 | ship-mixed-hosts, ship-resends-across-rotations, ship-conflict-on-a-different-instant, report-counts-each-login-once |
| hash-checks-first | verify checks every hash before any other condition, so close faults get the wrong seq and reason (defect 5). | 0.0 | 2 of 27 | gap-before-hash-mismatch, duplicate-before-hash-mismatch |
| no-malformed-check | verify accepts records with fields beyond the ten documented ones. | 0.0 | 1 of 27 | extra-field |
| report-raw-window | report compares `--since`/`--until` as strings and echoes them unchanged. | 0.0 | 2 of 27 | report-windows, report-counts-each-login-once |
| always-ok | verify prints `OK records=<n> segments=<m> head=<last hash>` for every ledger. | 0.0 | 17 of 27 | every tamper case |

## Determinism

- The oracle package was graded 20 times in a row with the verifier image (`qa/run_local.sh`):
  20 of 20 gave reward 1.
- The hidden event streams and the base ledger hash to the same value
  (`c6ad1b24...a479783`) in two separate interpreter runs inside the verifier image.
- No test reads the clock; every random draw comes from `random.Random(<literal>)`; the submitted
  code runs with `PYTHONHASHSEED=0` and `LC_ALL=C.UTF-8`.

## verifier-audit

Command: `PYTHONPATH=showcase/verifier-audit/src python3 -m verifier_audit check showcase/terminal-tasks/tasks/audit-chain-repair`
(output with `--min-severity info`; the default run prints the same and exits 0):

```text
showcase/terminal-tasks/tasks/audit-chain-repair/tests/test_auditchain.py:37: VA201 [info] `timeout=120` sets a 120 s limit, and instruction.md states no time requirement; a correct but slower solution fails here.
    | return subprocess.run(
    hint: State the limit in instruction.md, or raise it far above the slowest correct solution so that it only catches hangs.

1 finding(s): 0 warning, 1 info, in 1 of 1 task(s).
```

No warnings. The one info finding is the hang guard on each command; a correct command finishes
in well under a second (all 27 tests run in about 2 s).

## harbor lint

Command (from the parent of `terminal-bench/`):

```sh
uvx --from harbor==0.28.0 harbor lint --dangerously-trust-dataset \
    --dataset terminal-bench/tasks/dataset.toml showcase/terminal-tasks/tasks/audit-chain-repair
```

Result: no findings, exit 0. To confirm the Terminal-Bench rules were loaded, the same command on
a copy with the canary line removed from `instruction.md` and a wrong timeout in its last
sentence reported `terminal-bench/canary` and `terminal-bench/instruction-suffix` and exited 1.

With `--extend-select ALL`, Harbor's opt-in `root-agent` rule reports that `[agent].user` is not
set; Terminal-Bench does not enable that rule and its tasks run the agent as root.
