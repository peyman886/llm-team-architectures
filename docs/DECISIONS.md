# Decisions

One entry per decision that somebody could reasonably have made differently. Newest topics are at the end.

## D1. LangGraph for the team structure, our own code for the agents

A team architecture *is* a graph, so `build_graph()` can be read next to a drawing of the team. We use only
the graph part. The ready-made agents and tool calls of LangChain would call the model directly and bypass
`BudgetedLLMClient`, which the assignment requires for every call.

## D2. One text protocol instead of native function calling

Every architecture and every model uses the same format: one JSON line per action, file content in a fenced
block after it. Function calling differs between servers and is unreliable in small models, and long files
inside JSON strings break on escaping. A shared format keeps this variable constant.

## D3. Equal conditions are enforced by the code

`TeamContext` hands every team the same model gateway, workbench, trace and specification text. The definition
of done (`Workbench.is_green`) is shared too: green tests that are not older than the last code change.

## D4. QA in architecture C is partly code

Running the tests is a fixed step of the procedure, so the orchestrator does it. The model only explains
failures. Facts in `test_report.json` come from the tools and cannot be changed by the model.

The engineers cannot run tests themselves: `agent_tools` limits a role to its tools, and the workbench refuses
the rest. The first complete set with Gemini and the pilot with the local model were run without this limit.
In both, engineers ran the tests although their role prompt says "Use only `write_file`". Engineer 1 did it
before `exchange.py` existed, so every run of C from scratch got one `ImportError` that says nothing about the
team and counts as an integration error. We fixed the code and repeated the whole Gemini set in the registered
order. The prompts and the code paths of A and B did not change. The discarded traces are in the git history
(`cb299ca`).

## D5. Extra hidden tests

Agents see the public tests and repeat until they pass, so the public pass rate saturates. `tests_extra/`
holds 21 additional tests in the format that `evaluate.py` expects for hidden tests. They contain no
reference implementation: they check single rules of the specification and invariants over random orders.
The official file `metrics_summary.json` uses the public tests only and stays reproducible with the course
command; the stricter result is in `metrics_hidden.json`.

## D6. Local model as the main model, a free API as the second set

The assignment forbids paid APIs and rented GPUs. A local model has no quota and a real seed, and it cannot
change during the experiment. The same ten runs are repeated with a model on a free tier to see whether the
findings depend on the model. The two sets are never mixed: each has one model for all architectures.

## D7. No Docker

The project has one service, `llama-server`, and it runs natively because it needs the GPU, most of the RAM
and memory-mapped files from a fast disk. The Python part is a command line tool and the website is a folder
of static files. Containers would add a layer and solve no problem we have.

## D8. A static website

The site is generated from the result files once (`next build` with `output: "export"`). There is no backend
and no database. Code in the documentation is read from the repository during the build, so it cannot drift
away from the real code.

## D9. Bonus parts reuse the core

Contract Net is a new `Architecture`. The faulty peer is a subclass of the pipeline that changes one agent and
one step. The trading fee is only a new experiment file with its own specification and tests.

Contract Net has two change experiments. In `contract-net` D continues from its own code, as every team of the
assignment does. D did not finish scenario 1, so there it starts the change with failing tests while C starts
with a green build. That compares two histories, not two ways of handling a change. In `contract-net-from-c` D
therefore makes the same change on the workspaces that C started from. For this the experiment file got the
setting `source_team`; it was added after the freeze and touches no prompt and no step of a team. Both results
are reported.

## D10. Settings of the local server

`--ubatch-size 2048` instead of 512 raised the speed of prompt reading from 92 to 564 tokens per second,
because the expert weights travel to the GPU once per batch. Multi-token prediction (`--spec-type draft-mtp`)
wrote code about 20 % faster but was slightly slower on plain text, so we left it out: one thing less to
explain. The same prompt with the same seed gave the same text twice in a row.
