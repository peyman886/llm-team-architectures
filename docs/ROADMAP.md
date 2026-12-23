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
| 7 | Local model on the laptop GPU, pilot, ten official runs | in progress |
| 8 | Bonus runs with the local model | open |
| 9 | Analysis of the traces, report | open |
| 10 | Website and documentation | in progress |
| 11 | Package for hand-in, final review | open |

## Rules for repeating an experiment

An experiment is repeated only when its conditions were wrong (server error, wrong setting, changed prompt),
never because a team did badly. After a change of prompts or limits, all runs of the set are repeated.

The orchestrator code is frozen since the second Gemini set (23 December 2026, before the official runs of the
main set). In that set `s1_A_t2` failed because the model glued the action line to the opening fence three
times in a row, and our correction message did not name this mistake. A more tolerant parser would have saved
the run. We did not change it, because changing the harness after seeing a failure would mean choosing the
results. The failure stays in the data and is analysed in the report.
