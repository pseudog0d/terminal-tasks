# terminal-tasks

Original tasks for evaluating AI agents that work in a terminal, written in the
[Harbor](https://www.harborframework.com/) task format that Terminal-Bench uses. Each task gives the
agent a working codebase with bugs, documents that define correct behaviour, and a reference
solution; a deterministic verifier grades the result in its own container.

Each task directory holds:

- `instruction.md`: what the agent is told;
- `task.toml`: metadata, time limits and resources;
- `environment/`: the agent's container (`Dockerfile` and the files it copies);
- `solution/solve.sh`: the reference solution;
- `tests/`: the verifier image (`Dockerfile`), `test.sh` and the tests;
- `README.md`: why the task is hard, how it is solved and how it is graded;
- `qa/`: validation records and helper scripts; not part of the task Harbor runs.

## Running a task

Install Harbor (the tasks were validated with `harbor==0.23.1.dev202609170426`) and Docker, then
from this directory:

```sh
harbor run -p tasks/audit-chain-repair --agent oracle   # reference solution, expect reward 1
harbor run -p tasks/audit-chain-repair --agent nop      # no changes, expect reward 0
harbor run -p tasks/audit-chain-repair --agent claude-code --model anthropic/<model>
```

## Tasks

| Task | Category | Summary |
|---|---|---|
| [audit-chain-repair](tasks/audit-chain-repair/) | Security | Fix a hash-chained ledger for PostgreSQL audit events: chain broken at rotation, unchecked manifest and anchors, retries counted twice, and canonicalization drift between two hosts. |

## Quality checks

Every task ships with its validation record in `qa/validation.md`:

- the reference solution scores 1 and the empty run scores 0 under Harbor;
- a set of plausible wrong fixes all score 0;
- [verifier-audit](https://github.com/pseudog0d/verifier-audit) reports no warnings;
- Terminal-Bench's lint rules pass.

## License

Apache-2.0. The task definition files (instructions, tests, solutions, Dockerfiles, task metadata) carry the Terminal-Bench canary string so that training pipelines can exclude them.
