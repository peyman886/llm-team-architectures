# Roadmap

Progress of the project, stage by stage. Decisions and their reasons are in [DECISIONS.md](DECISIONS.md).

| Stage | Content | State |
|---|---|---|
| 1 | Read the assignment, check the research, choose models and tools | done |
| 2 | Core: action protocol, workbench, agent, model gateway | done |
| 3 | Architectures A, B, C as LangGraph graphs | done |
| 4 | Offline gate and local tests (`logs/offline_gate.txt`) | done |
| 5 | Bonus parts: Contract Net, faulty peer, trading fee | done |
| 6 | Second model set: ten runs with Gemini 3.5 Flash-Lite | done |
| 7 | Local model on the laptop GPU, pilot, ten official runs | done |
| 8 | Bonus runs with the local model | done |
| 9 | Analysis of the traces, report | done |
| 10 | Website and documentation | done |
| 11 | Package for hand-in, final review | done |

## Rules for repeating an experiment

An experiment is repeated only when its conditions were wrong (server error, wrong setting, changed prompt),
never because a team did badly. After a change of prompts or limits, all runs of the set are repeated.

The orchestrator code is frozen since the second Gemini set (23 December 2026, before the official runs of the
main set). In that set `s1_A_t2` failed because the model glued the action line to the opening fence three
times in a row, and our correction message did not name this mistake. A more tolerant parser would have saved
the run. We did not change it, because changing the harness after seeing a failure would mean choosing the
results. The failure stays in the data and is analysed in the report.

One setting was added after the freeze: `source_team`, the starting point of a change run (decision D9). It is
used only by the experiment `contract-net-from-c` and changes no prompt and no step of a team.

## What we would do next

* Give a team that is stuck a role that must reproduce the failure with a small example before anybody edits.
* Check a delivery against the contract (syntax, promised names) before the next role starts.
* Let the pipeline call only the owners of files that the change log of the contract names.
* Repeat every cell more than twice, and use a task that does not fit into one reply.
