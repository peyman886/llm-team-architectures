# Notes for coding assistants

Course assignment: compare LLM team architectures that build a small exchange (`mini_exchange`).

## Hard rules

* Never write or repair code of the package `mini_exchange`, and never put engine code into prompts, tests or
  documentation. Only the agents of a run may produce it, through `BudgetedLLMClient`.
* Never edit anything in `starter_kit/`, `runs/`, `logs/` or `experiments/`. To change a result, run it again.
* Keys live in `.env` only. Never print them.
* All architectures of an experiment share one model profile and one set of limits.

## Commands

    uv sync                                   # install
    uv run pytest -n 6                        # tests of the orchestrator (no model needed)
    uv run ruff check . && uv run mypy        # style and types
    uv run teamlab run <experiment> [run_id]  # experiments are the files in configs/experiments
    uv run teamlab evaluate <experiment>
    uv run python scripts/build_diagrams.py   # redraw the figures of the documentation
    pnpm --dir web dev                        # website on http://localhost:3003

## Layout

`src/teamlab`: `core` (one agent step), `llm` (model access), `architectures` (teams as graphs),
`experiments` (plan and run), `evaluation` (course evaluator). Lower layers never import higher ones.
Decisions are in `docs/DECISIONS.md`, progress in `docs/ROADMAP.md`.
