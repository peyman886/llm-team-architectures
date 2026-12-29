# LLM team architectures on `mini_exchange`

Homework 4, Multi-Agent Systems (IUST). Peyman Naseri, student ID 405922512.

Repository: <https://github.com/peyman886/llm-team-architectures>

Three teams of LLM agents build a small exchange from scratch and then face a change of requirements. Model, tools,
specification and limits are the same for all of them. Only the way of working together differs:

- **A (Single ReAct):** one agent with all tools, permissive mode
- **B (Free-Text Team):** PM, Developer and Reviewer on a free-text message board, permissive mode
- **C (SOP Pipeline):** Architect, Engineer1, Engineer2 and QA with a contract, file ownership and formal handoffs,
  guarded mode

The code of the package `mini_exchange` in every folder of `runs/` was written only by the agents of that run, through
`BudgetedLLMClient`.

The report, the website and its documentation are in Persian.

## Results of the ten official runs

Means of two trials with the local model. In scenario 2 the pass rates count the base and the change tests together.

| Team and scenario | Public tests | With our hidden tests | Tokens |
|---|---|---|---|
| A, build | 100% | 100% | 13,591 |
| B, build | 96.8% | 50% | 101,669 |
| C, build | 100% | 95.9% | 66,074 |
| B, change | 97.8% | 95.2% | 82,477 |
| C, change | 100% | 97.4% | 33,894 |

Two trials per cell are observations, not statistical evidence. The analysis is in `report.pdf`.

## Where things are

| Path | Content |
|---|---|
| `src/teamlab/` | orchestrator and architectures |
| `configs/` | models, run order and limits |
| `tests_local/` | offline gate and tests of the orchestrator with a fake model |
| `tests_extra/` | our hidden tests, never seen by the agents |
| `runs/`, `logs/`, `metrics_summary.json` | the ten official runs, their traces and metrics |
| `experiments/` | second model and bonus parts, each with the same structure |
| `report.pdf`, `report.html` | analysis report |
| `web/` | website with results, replay of the runs and documentation of the code |
| `docs/` | decisions, roadmap and background research |
| `starter_kit/` | course kit, unchanged |

## Settings of the experiment

| | Official runs (`runs/`) | Second set (`experiments/gemini-flash-lite/`) |
|---|---|---|
| Model ID | `qwen4-35b-a3b-ud-iq3_s` | `gemini-3.5-flash-lite` |
| Weights and version | `unsloth/Qwen4-35B-A3B-GGUF`, quantization `UD-IQ3_S` | hosted model |
| Provider | local, `llama.cpp b13638` on an RTX 2080 Max-Q 8 GB | free tier of Google AI Studio |
| Run date | 2026-12-23 | 2026-12-23 |
| `temperature` | 0.2 | 0.2 |
| Output cap per call | 8192 tokens | 8192 tokens |
| Input cap per call | 24000 tokens | 24000 tokens |
| `seed` | trial 1: 1405, trial 2: 1406 | not accepted by the service, `null` in the trace |

**Optional caps**, the same for all architectures of a scenario:

- Scenario 1: at most 30 calls and 200,000 tokens
- Scenario 2: at most 20 calls and 150,000 tokens

**Run order** in both sets (trial 2 reverses trial 1, to spread effects of time):

```text
s1_A_t1  s1_B_t1  s1_C_t1  s1_C_t2  s1_B_t2  s1_A_t2  s2_B_t1  s2_C_t1  s2_C_t2  s2_B_t2
```

Scenario 2 starts from an independent copy of the final workspace of the same architecture and trial (checkpoint
`CP_pre_change`).

## Installation

You need [uv](https://docs.astral.sh/uv/), and for the website Node.js 22 or newer with `pnpm`.

```powershell
uv sync
```

It also works without `uv`: create a Python 3.12 environment, then run `pip install -r requirements.txt` and
`pip install --no-deps -e .`.

## Reproduce the metrics

This needs no model and writes exactly the same `metrics_summary.json`:

```powershell
uv run python starter_kit/evaluate.py --runs-dir runs --logs-dir logs --public-tests starter_kit/tests_public --output metrics_summary.json
```

## Offline gate and tests

```powershell
uv run pytest -n 6
```

After an installation with `pip`, plain `pytest` without `-n 6` is enough. The recorded output of the gate, taken before
the first real run, is `logs/offline_gate.txt`.

## Run the experiments again

1. Download the weights (about 30 GB) and start the model server. The binaries of `llama.cpp b13638` (Windows, CUDA)
   must be in `.local/llama.cpp`.

```powershell
uv run python scripts/fetch_model.py
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\serve_local.ps1
```

2. Run and evaluate an experiment in another terminal. Its name is the name of a file in `configs/experiments`: `main`,
   `gemini-flash-lite`, `contract-net`, `contract-net-from-c`, `faulty-peer` or `trading-fee`. A finished run is not
   overwritten unless you pass `--overwrite`.

```powershell
uv run teamlab run main
```

```powershell
uv run teamlab evaluate main
```

For the second set, copy `.env.example` to `.env` and put a free Google AI Studio key in it. Keys are never written to
a trace.

The effect of the trading fee on the conservation of cash is checked by:

```powershell
uv run python scripts/check_fee_conservation.py
```

## Website and documentation

```powershell
pnpm --dir web install
```

```powershell
pnpm --dir web dev
```

Then open `http://localhost:3003`. The documentation section explains the whole code from zero.

## Use of AI tools

The implementation and the writing were done with the help of Claude Code (Anthropic). The background research used one
deep research prompt (`docs/research/research-prompt.md` and `docs/research/research-report.md`). Details are in
`ai_chats.md`.
