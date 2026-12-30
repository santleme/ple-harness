"""Counts tokens and time per role and phase, for the serve log.

Holds numbers and fixed labels only: no task text, tool arguments, file names
or model output ever reach it.

Roles and phases: `worker/work`, `checker/review`, `worker/fix`, and in variants
`worker/final-check` and `worker/delivery-check`. Inside a phase
a model call is a `turn`, `notes` (written before the context is cleared) or
`closing` (the answer asked for when time runs out).
"""

from __future__ import annotations

import collections
import json
import sys
import time
from typing import Any

TOKENS = ("input", "cache_read", "cache_write", "output", "reasoning")


class Telemetry:
    """The counters of one task."""

    def __init__(self) -> None:
        self.started = time.monotonic()
        self.phases: dict[str, collections.Counter] = {}
        self.current = collections.Counter()  # before the first phase
        self.since = self.started

    def phase(self, name: str) -> None:
        """Starts (or resumes) a phase; its wall time ends the one before."""
        self._close()
        self.current = self.phases.setdefault(name, collections.Counter())

    def _close(self) -> None:
        now = time.monotonic()
        self.current["wall_sec"] += now - self.since
        self.since = now

    def model(self, kind: str, seconds: float, reply: Any) -> None:
        """Counts one attempt at a model call; `reply` is None if it failed.

        A failed or interrupted attempt may still be billed, but the provider
        reports no usage for it, so it is counted apart.
        """
        c = self.current
        if reply is None:
            c["failed_calls"] += 1
            c["failed_sec"] += seconds
            return
        c["calls"] += 1
        c["model_sec"] += seconds
        c[f"{kind}_calls"] += 1
        c[f"{kind}_input"] += reply.input_tokens
        if not reply.input_tokens:
            c["calls_without_usage"] += 1
        c["input"] += reply.input_tokens
        c["cache_read"] += reply.cached_tokens
        c["cache_write"] += reply.cache_write_tokens
        c["output"] += reply.output_tokens
        c["reasoning"] += reply.reasoning_tokens
        # tokens in the provider's own total that it put in neither count
        c["unassigned"] += reply.unassigned_tokens
        c["max_context"] = max(
            c["max_context"], reply.input_tokens + reply.output_tokens
        )

    def tool(self, seconds: float) -> None:
        self.current["tool_calls"] += 1
        self.current["tool_sec"] += seconds

    def waited(self, seconds: float) -> None:
        self.current["retry_wait_sec"] += seconds

    def spent(self) -> dict[str, float]:
        """What the task has used so far, for the agent's own budgeting."""
        rows = self.phases.values()
        return {
            "minutes": (time.monotonic() - self.started) / 60,
            "input": sum(c["input"] for c in rows),
            "output": sum(c["output"] for c in rows),
        }

    def summary(self) -> dict[str, Any]:
        self._close()
        total: collections.Counter = collections.Counter()
        for c in self.phases.values():
            for key, value in c.items():
                total[key] = (
                    max(total[key], value) if key == "max_context" else total[key] + value
                )
        rows = {**self.phases, "total": total}
        out = {name: self._row(c) for name, c in rows.items()}
        out["total"]["wall_sec"] = round(time.monotonic() - self.started, 1)
        return out

    @staticmethod
    def _row(c: collections.Counter) -> dict[str, Any]:
        row: dict[str, Any] = {"calls": c["calls"]}
        row.update({key: c[key] for key in TOKENS})
        row["input_new"] = c["input"] - c["cache_read"] - c["cache_write"]
        for key, value in sorted(c.items()):
            if key not in row and value:
                row[key] = round(value, 1) if key.endswith("_sec") else value
        return row

    def report(self) -> None:
        """Prints one JSON line per phase, then the total."""
        for name, row in self.summary().items():
            line = json.dumps({"phase": name, **row})
            print(f"telemetry {line}", file=sys.stderr, flush=True)
