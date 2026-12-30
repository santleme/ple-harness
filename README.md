# ple-harness

Harness for the PLE competition. Works with Gemini 4 Neon and Claude Opus 5.5.

| File | Role |
|---|---|
| `submission.yaml` | Model, install and serve commands, settings |
| `serve.py` | Entry point |
| `harness.py` | Prompts, tools, MCP, worker loop, review by a fresh checker |
| `telemetry.py` | Token and time counts per role and phase, printed to the serve log |
| `llm.py` | Model backends: OpenAI Chat Completions, Anthropic Messages |
| `verify_delivery.py` | Opens delivered files and compares values with stated limits (off by default) |
| `taskbridge.py` | Evaluator protocol; unmodified copy of the PLE sample |

A worker does the task. A checker then reviews the files in a new conversation
without write tools, and the worker fixes what it confirms. Each conversation
only grows: past `COMPACT_AT_TOKENS` it restarts from the task and the model's
own notes, so thought signatures and the prompt cache stay valid.

## Settings (`env` in `submission.yaml`)

| Variable | Default |
|---|---|
| `REASONING_EFFORT` | `max` for Claude, `high` for others |
| `VERIFY_ROUNDS` | `1`; `0` turns the review off |
| `COMPACT_AT_TOKENS` | `150000` |
| `MAX_OUTPUT_TOKENS` | `64000` |
| `DELIVERY_CHECK`, `EXPERIMENT_LOG`, `FINAL_CHECK` | off; `1` turns on a mechanism under test (`experiments.md`) |
| `VISION` | off; `1` gives the agent `view_image` (images and PDF pages) and shows it the images that MCP tools return |
| `PATIENT_RETRY` | off; `1` keeps retrying a failed model call every 120 s while the task has time left |
| `MODEL_API_STYLE` | `anthropic` for Claude with a native endpoint, else `chat` |

## Check

From a clone of the PLE repository next to this one, with `MODEL_PROXY_URL` and
`MODEL_PROXY_KEY` set (see its `kit/model_proxy`):

    uv run python -m kit check ../ple-harness --cancel-test

## License

Apache-2.0. `taskbridge.py` and the Chat Completions stream handling in `llm.py`
come from the PLE repository's samples, Copyright 2026 Google LLC.
