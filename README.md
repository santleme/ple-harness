# ple-harness

Harness for the PLE competition. Works with Gemini 4 Neon and Claude Opus 5.5.

| File | Role |
|---|---|
| `submission.yaml` | Model, install and serve commands, settings |
| `serve.py` | Entry point |
| `harness.py` | Prompts, tools, MCP, worker loop, review by a fresh checker |
| `telemetry.py` | Token and time counts per role and phase, printed to the serve log |
| `llm.py` | Model backends: OpenAI Chat Completions, Anthropic Messages |
| `verify_delivery.py` | Finds the files the task names, and opens the new ones, before a run may end |
| `taskbridge.py` | Evaluator protocol; the PLE sample, changed to log no task content and to stop at the deadline |

A worker does the task. Before the run may end, code looks on disk for the files
the task names and hands the work back if one is missing or does not open. An
optional checker then reviews the files in a new conversation without write
tools, and the worker fixes what it confirms. Each conversation only grows: past `COMPACT_AT_TOKENS` it restarts from the task and the model's
own notes, so thought signatures and the prompt cache stay valid.

Tool calls returned together by the model run one at a time, in its order: a
later one may use a file an earlier one wrote. Turns that must not use tools
(notes and the closing summary) still send the tool definitions, with
`tool_choice` set to `none`, so the cached prefix stays the same.

## Settings (`env` in `submission.yaml`)

| Variable | Default |
|---|---|
| `REASONING_EFFORT` | `max` for Claude, `high` for others |
| `WORK_MINUTES` | `40`; time for the work itself. A reply already being written may run 15 minutes past it. The final check, if on, has 15 minutes of its own |
| `VERIFY_ROUNDS` | `0`; `1` adds a review by a fresh agent |
| `COMPACT_AT_TOKENS` | `150000` |
| `MAX_OUTPUT_TOKENS` | `64000` |
| `FINAL_CHECK` | `1` in `submission.yaml`; makes the worker read its files once more against the task before they are final |
| `STOP_ON_DELIVERY` | `1`; ends the work when every file the task names is in place and opens, then the final check runs. Only for tasks that ask for data or drawings; written documents, and tasks that name no new file, are not cut |
| `VISION` | `1` in `submission.yaml`; gives the agent `view_image` (images and PDF pages) and shows it the images that MCP tools return |
| `MODEL_API_STYLE` | `anthropic` for Claude with a native endpoint, else `chat` |

## Check

From a clone of the PLE repository next to this one, with `MODEL_PROXY_URL` and
`MODEL_PROXY_KEY` set (see its `kit/model_proxy`):

    uv run python -m kit check ../ple-harness --cancel-test

The tests in `tests/` need only `requirements.txt` and no model:

    python -m unittest discover tests

## License

Apache-2.0. `taskbridge.py` and the Chat Completions stream handling in `llm.py`
come from the PLE repository's samples, Copyright 2026 Google LLC.
