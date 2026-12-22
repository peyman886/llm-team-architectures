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
