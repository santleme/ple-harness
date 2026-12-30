"""The agent: a worker that does the task, then a fresh checker that reviews it.

`solve` is what the evaluator's session runs. The model side is in `llm.py`,
the wire protocol in `taskbridge.py` (an unmodified copy of the PLE sample).
"""

from __future__ import annotations

import asyncio
import base64
import itertools
import json
import os
import posixpath
import re
import shlex
import sys
import time
from typing import Any

import llm
import taskbridge
import telemetry
import verify_delivery
from llm import Call, ModelError, Tool

VERIFY_ROUNDS = int(os.environ.get("VERIFY_ROUNDS", "1"))
# Mechanisms under test, each off unless its variable is 1 (see experiments.md)
DELIVERY_CHECK = os.environ.get("DELIVERY_CHECK") == "1"
EXPERIMENT_LOG = os.environ.get("EXPERIMENT_LOG") == "1"
FINAL_CHECK = os.environ.get("FINAL_CHECK") == "1"
VISION = os.environ.get("VISION") == "1"
PATIENT_RETRY = os.environ.get("PATIENT_RETRY") == "1"  # until the time runs out
DELIVERY_ROUNDS = 2  # times an unresolved delivery check is handed back
COMPACT_AT_TOKENS = int(os.environ.get("COMPACT_AT_TOKENS", "150000"))
TOOL_RESULT_CHARS = 30_000
# MCP tools beyond this go behind mcp_find / mcp_call instead of in every request
DIRECT_MCP_CHARS, DIRECT_MCP_TOOLS = 40_000, 100
WRAP_UP_SEC = 180  # kept for the final summary; a quarter of a short task
MIN_CHECK_SEC = 900  # tasks shorter than this are not reviewed
CHECK_SHARE = 0.2  # of the time, kept for the review and its fixes
RETRY_WAITS = (5, 15, 30, 60, 120)
IMAGE_BYTES = 3_700_000  # 5 MB in base64, the smallest limit among the providers
IMAGE_TYPES = {
    b"\x89PNG": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"GIF8": "image/gif",
    b"RIFF": "image/webp",
}

WORKER = """\
You are an expert engineer working on a task in a Linux container. Your tools \
act inside it; bash starts in {workdir}. The container has no internet access.{mcp}

How to work:
- Read the whole task and the files you were given before choosing an approach. \
List every requirement, limit and deliverable the task states.
- If the task sets hard limits and something to optimize, first reach a design \
that meets every hard limit, save it as the deliverable, and only then improve \
the objective. A design that breaks one hard limit is worth far less than a \
costlier one that breaks none.
- Compute with code rather than by hand, and check units.
- When the task says how the result is checked, run that check yourself.
- Write each deliverable exactly where, under the name and in the format the \
task asks for. Write it early, then improve it.
- Produce office and binary formats with code, so they are real files.
- Before you finish, open every deliverable again and check that it is complete \
and agrees with your calculations.
- You have about {minutes} minutes in total; the time left follows your tool results.

When the work is done, answer without calling a tool: a short summary of what \
you delivered (the path of each file) and the key results. That answer is \
graded together with your files."""

CHECKER = """\
You review another engineer's finished work in a Linux container before it is \
graded. bash starts in {workdir}. The container has no internet access.{mcp}

Do not change, create or delete anything in the working directory; put scratch \
files under /tmp. Judge only by the task's own text and by what is in the files:
- Every deliverable exists at the exact path, with the right name and format, \
and opens.
- Recompute each stated limit independently from the delivered values, with \
code. Do not trust the numbers the work reports about itself.
- Every item the task asks for is answered, and files and summary agree.

Report only defects you confirmed. If there are none, answer with the single \
word PASS. Otherwise answer with a numbered list: what is wrong, the evidence, \
and what the task requires."""

REVIEW = """\
The task given to the engineer:
<task>
{task}
</task>

The engineer's final answer:
<answer>
{answer}
</answer>

Review the work."""

FIX = """\
An independent review of your files reported the points below. Check each one, \
fix what is really wrong, and leave alone what is right. Then answer again with \
the complete final summary; it replaces the earlier one, so it must stand alone \
and not mention this review.

{gaps}"""

CLOSE_WORK = """\
Answer with your final summary: what you delivered, where, and the key results."""
CLOSE_REVIEW = """\
Answer with the numbered list of the defects you have confirmed so far, or PASS \
if there are none."""

CHECK_MISSING = """\
Before this is final, call check_delivery on what you delivered. Then answer \
again with the complete final summary."""

CHECK_FAILED = """\
check_delivery was run again on your final files:

{report}

Resolve the problems, then answer again with the complete final summary."""

FINAL = """\
Before this is final, go back to the task:
<task>
{task}
</task>

For each thing it asks for, find where your delivered files answer it. Fix what \
is missing or wrong, then answer again with the complete final summary."""

NOTES = """\
This conversation is about to be cleared to save context. Write the notes you \
need to continue without it: what you found in the files, every file you created \
or changed (path and state), the numbers and decisions so far, and what remains \
to do. Be specific. The task's text will be kept."""


def spec(name: str, description: str, required: list[str], **properties: Any) -> Tool:
    schema = {"type": "object", "properties": properties, "required": required}
    return Tool(name, description, schema)


TEXT = {"type": "string"}
READ_TOOLS = [
    spec(
        "bash",
        "Run a bash command and return its exit code and output. Each call is a "
        "new shell in the working directory: only files persist between calls.",
        ["command"],
        command=TEXT,
        timeout_sec={"type": "integer", "description": "Default 120."},
    ),
    spec("read_file", "Read a text file.", ["path"], path=TEXT),
]
WRITE_TOOLS = [
    spec(
        "write_file",
        "Create or overwrite a file; parent directories are created.",
        ["path", "content"],
        path=TEXT,
        content=TEXT,
        append={
            "type": "boolean",
            "description": "Add to the end instead (for a large file in parts).",
        },
    ),
    spec(
        "edit_file",
        "Replace exact text in a file. old_text must occur exactly once unless "
        "replace_all is true.",
        ["path", "old_text", "new_text"],
        path=TEXT,
        old_text=TEXT,
        new_text=TEXT,
        replace_all={"type": "boolean"},
    ),
]
VISION_TOOL = spec(
    "view_image",
    "Look at a PNG, JPEG, GIF or WebP image, or at one page of a PDF.",
    ["path"],
    path=TEXT,
    page={"type": "integer", "description": "Page of a PDF. Default 1."},
    dpi={"type": "integer", "description": "For a PDF. Default 110."},
)
DELIVERY_TOOL = spec(
    "check_delivery",
    "Open your delivered files and compare values read back from them with the "
    "limits the task and its documents set. Reports problems and margins.",
    ["files"],
    files={"type": "array", "items": TEXT, "description": "Every deliverable's path."},
    command={
        "type": "string",
        "description": "Bash command that reads the delivered files and prints one "
        "line of JSON: {name: number}. Print the value itself, not its "
        "distance to the limit.",
    },
    checks={
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "name": TEXT,
                "op": {"type": "string", "enum": ["<=", ">=", "<", ">", "=="]},
                "limit": {"type": "number"},
                "requirement": {"type": "string", "description": "Its wording."},
                "source": {
                    "type": "string",
                    "description": "Document and clause, if not the task itself.",
                },
            },
            "required": ["name", "op", "limit", "requirement"],
        },
    },
)
EXPERIMENT_TOOL = spec(
    "run_experiment",
    "Run a command that tries a design or a search, and log it. Returns its output, "
    "the log of all trials so far and what you have spent; the log outlives a "
    "cleared conversation. Whether another trial is worth it is up to you.",
    ["label", "command"],
    label={"type": "string", "description": "What this trial changes."},
    command={
        "type": "string",
        "description": "Its last output line is logged: print the result there.",
    },
    timeout_sec={"type": "integer", "description": "Default 120."},
)
MCP_TOOLS = [
    spec(
        "mcp_find",
        "Show the description and parameters of the task's own tools that match.",
        ["query"],
        query={"type": "string", "description": "A tool name, or a few words."},
    ),
    spec(
        "mcp_call",
        "Run one of the task's own tools.",
        ["tool", "arguments"],
        tool={"type": "string", "description": "The tool's name as listed."},
        arguments={"type": "object"},
    ),
]


class OutOfTime(Exception):
    """The time kept for later steps has been reached."""


def clip(text: str, limit: int = TOOL_RESULT_CHARS) -> str:
    """Cuts the middle out of a long text."""
    if len(text) <= limit:
        return text
    head = limit * 2 // 3
    cut = len(text) - limit
    return f"{text[:head]}\n[... {cut} characters cut ...]\n{text[head - limit:]}"


class Toolbox:
    """Runs tool calls in the task container and on the task's MCP servers."""

    def __init__(self, session: taskbridge.Session, meter: telemetry.Telemetry):
        self.session = session
        self.mcp: dict[str, tuple[taskbridge.MCPClient, dict[str, Any]]] = {}
        self.mcp_tools: list[Tool] = []
        self.mcp_prompt = ""
        self.meter = meter
        self.delivery: dict[str, Any] | None = None  # the last check_delivery call
        self.trials: list[str] = []
        self.images: list[llm.Image] = []  # shown by the call that is running

    async def connect(self) -> None:
        servers: dict[str, list[str]] = {}
        for server in self.session.mcp_servers:
            label = str(server.get("name") or "mcp")
            try:
                client = taskbridge.MCPClient(
                    self.session, server["url"], client="ple-harness"
                )
                await client.initialize()
                tools = await client.list_tools()
            except (taskbridge.TaskError, RuntimeError, ValueError, KeyError) as exc:
                await self.session.log(f"MCP server {label} unavailable: {exc}")
                continue
            for t in tools:
                base = re.sub(r"[^A-Za-z0-9_-]", "_", f"{label}__{t['name']}")[:60]
                name, n = base, 1
                while name in self.mcp:
                    n += 1
                    name = f"{base}_{n}"
                self.mcp[name] = (client, t)
                servers.setdefault(label, []).append(name)
        if not self.mcp:
            return
        direct = [
            Tool(
                name,
                (t.get("description") or t["name"])[:1024],
                {k: v for k, v in (t.get("inputSchema") or {}).items() if k != "$schema"}
                or {"type": "object", "properties": {}},
            )
            for name, (_, t) in self.mcp.items()
        ]
        size = sum(len(json.dumps(t.parameters)) + len(t.description) for t in direct)
        if size <= DIRECT_MCP_CHARS and len(direct) <= DIRECT_MCP_TOOLS:
            self.mcp_tools = direct
            self.mcp_prompt = (
                "\n\nThe task also offers its own tools (named <server>__<tool>)."
            )
        else:
            self.mcp_tools = MCP_TOOLS
            catalog = "\n".join(f"{s}: {', '.join(n)}" for s, n in servers.items())
            self.mcp_prompt = (
                "\n\nThe task also offers its own tools, listed below by server. "
                "Call mcp_find to see a tool's parameters, then mcp_call to run "
                f"it.\n{catalog}"
            )

    async def run(self, call: Call, allowed: set[str], floor: float) -> str:
        """Runs one call and returns its result, or `error: ...` as text."""
        name, args = call.name, call.arguments
        if args is None:
            return f"error: {call.error}; send the call again"
        await self.session.log(f"{name} {json.dumps(args)[:400]}")
        if name not in allowed:
            return f"error: there is no tool named {name}"
        try:
            if name == "mcp_find":
                return clip(self.find(str(args["query"])))
            if name == "mcp_call":
                name, args = str(args["tool"]), args.get("arguments") or {}
                args = json.loads(args) if isinstance(args, str) else args
                if name not in self.mcp:
                    return f"error: no tool named {name!r}; use mcp_find"
            if name in self.mcp:
                client, t = self.mcp[name]
                return clip(self.mcp_text(await client.call_tool(t["name"], args)))
            if name == "bash":
                return clip(await self.bash(floor, **args))
            if name == "run_experiment":
                return await self.run_experiment(floor, **args)
            if name == "check_delivery":
                self.delivery = args
                return clip((await self.check_delivery(floor, **args))[1])
            return clip(await getattr(self, name)(**args))
        except (KeyError, TypeError) as exc:
            return f"error: wrong arguments for {name}: {exc}"
        except (taskbridge.TaskError, AttributeError, RuntimeError, ValueError) as exc:
            return f"error: {exc}"

    def find(self, query: str) -> str:
        words = re.findall(r"[a-z0-9]+", query.lower())

        def score(name: str) -> int:
            text = f"{name} {self.mcp[name][1].get('description') or ''}".lower()
            in_name = sum(w in name.lower() for w in words)
            return 100 * (query == name) + 3 * in_name + sum(w in text for w in words)

        best = [n for n in sorted(self.mcp, key=score, reverse=True)[:8] if score(n)]
        if not best:
            return f"no tool matches {query!r}; the names are in the system prompt"
        return "\n\n".join(
            f"{n}: {(self.mcp[n][1].get('description') or '')[:1000]}\n"
            f"parameters: {json.dumps(self.mcp[n][1].get('inputSchema') or {})}"
            for n in best
        )

    def mcp_text(self, result: dict[str, Any]) -> str:
        parts = []
        for item in result.get("content") or []:
            kind = item.get("type") if isinstance(item, dict) else None
            if kind == "text":
                parts.append(str(item.get("text", "")))
            elif kind in ("resource", "resource_link"):
                parts.append(json.dumps(item))
            elif kind == "image" and self.show(item.get("mimeType"), item.get("data")):
                parts.append("[the image follows]")
            else:
                parts.append(f"[{kind or 'unknown'} content not shown]")
        if not parts and result.get("structuredContent") is not None:
            parts.append(json.dumps(result["structuredContent"]))
        text = "\n".join(parts) or "(no content)"
        return f"error: {text}" if result.get("isError") else text

    def path(self, path: str) -> str:
        return posixpath.join(self.session.workdir, path)

    async def bash(self, floor: float, command: str, timeout_sec: int = 120) -> str:
        cap = int(self.session.limits.get("exec_timeout_sec") or 600)
        left = self.session.time_left()
        if left is not None:
            cap = min(cap, max(1, int(left - floor)))
        timeout = taskbridge.positive_int(timeout_sec, 120, cap)
        result = await self.session.exec(command, timeout)
        note = f" (stopped after {timeout} s)" if result.get("timed_out") else ""
        return f"exit code {result['exit_code']}{note}\n{result['output'] or '(no output)'}"

    async def run_experiment(
        self, floor: float, label: str, command: str, timeout_sec: int = 120
    ) -> str:
        started = time.monotonic()
        output = await self.bash(floor, command, timeout_sec)
        seconds = time.monotonic() - started
        last = output.strip().splitlines()[-1]
        self.trials.append(f"{label[:120]} | {seconds:.0f} s | {last[:300]}")
        spent = self.meter.spent()
        return (
            f"{clip(output)}\n\n{self.trial_log()}\nSpent so far: "
            f"{spent['minutes']:.0f} minutes, {spent['input']:,} input and "
            f"{spent['output']:,} output tokens."
        )

    def trial_log(self) -> str:
        first = max(0, len(self.trials) - 30)
        rows = [f"{n}. {t}" for n, t in enumerate(self.trials, 1)][first:]
        return "Trials so far:\n" + "\n".join(rows) if rows else ""

    async def check_delivery(
        self,
        floor: float,
        files: list[str],
        command: str = "",
        checks: list[dict[str, Any]] | None = None,
    ) -> tuple[bool, str]:
        """Returns (no problems, report) for the files as they are now."""
        problems, margins, opened = [], [], 0
        for path in files:
            try:
                data = await self.session.read_file(self.path(path))
            except taskbridge.TaskError as exc:
                if "10 MB" not in str(exc):  # it exists, but is too large to open here
                    problems.append(f"{path} cannot be read: {exc}")
                continue
            opened += 1
            problems += await asyncio.to_thread(verify_delivery.inspect, path, data)
        if checks:
            output = await self.bash(floor, command or "true")
            try:
                values = verify_delivery.parse_values(output)
            except ValueError as exc:
                problems.append(f"{exc}:\n{clip(output, 1500)}")
            else:
                more, margins = verify_delivery.compare(
                    checks, values, self.session.instruction
                )
                problems += more
        return not problems, verify_delivery.render(problems, margins, opened)

    def show(self, mime: Any, data: Any) -> bool:
        """Queues a base64 image for the model. False if it cannot be shown."""
        if not VISION or mime not in IMAGE_TYPES.values() or not isinstance(data, str):
            return False
        if not data or len(data) > IMAGE_BYTES * 4 / 3 + 4:
            return False
        self.images.append(llm.Image(mime, data))
        return True

    async def view_image(self, path: str, page: int = 1, dpi: int = 110) -> str:
        full = self.path(path)
        if path.lower().endswith(".pdf"):
            page = taskbridge.positive_int(page, 1, 100_000)
            dpi = taskbridge.positive_int(dpi, 110, 300)
            out = f"/tmp/view-{time.monotonic_ns()}"
            made = await self.session.exec(
                f"pdftoppm -png -singlefile -r {dpi} -f {page} -l {page} "
                f"{shlex.quote(full)} {out}",
                120,
            )
            if made["exit_code"]:
                return f"error: the page was not rendered: {made['output'][:500]}"
            full = f"{out}.png"
        data = await self.session.read_file(full)
        mime = next((m for sig, m in IMAGE_TYPES.items() if data.startswith(sig)), None)
        if mime is None:
            return f"error: {path} is not a PNG, JPEG, GIF, WebP or PDF file"
        if not self.show(mime, base64.b64encode(data).decode()):
            return (
                f"error: the image is {len(data)} bytes, over {IMAGE_BYTES}; make a "
                "smaller copy, a crop, or use a lower dpi"
            )
        return "[the image follows]"

    async def read_file(self, path: str) -> str:
        data = await self.session.read_file(self.path(path))
        if b"\0" in data[:8192]:
            return f"{path} is binary ({len(data)} bytes); inspect it with bash"
        return data.decode("utf-8", "replace") or "(empty file)"

    async def write_file(self, path: str, content: str, append: bool = False) -> str:
        size = await self.session.write_file(
            self.path(path), content, append=bool(append)
        )
        return f"{path} now holds {size} bytes"

    async def edit_file(
        self, path: str, old_text: str, new_text: str, replace_all: bool = False
    ) -> str:
        text = (await self.session.read_file(self.path(path))).decode("utf-8")
        count = text.count(old_text) if old_text else 0
        if not count:
            return f"error: old_text was not found in {path}"
        if count > 1 and not replace_all:
            return f"error: old_text occurs {count} times in {path}; add context"
        await self.session.write_file(self.path(path), text.replace(old_text, new_text))
        return f"replaced {count} occurrence(s) in {path}"


class Agent:
    """One role's conversation and tool loop."""

    def __init__(
        self,
        session: taskbridge.Session,
        box: Toolbox,
        system: str,
        tools: list[Tool],
        task: str,
        public: bool,
        meter: telemetry.Telemetry,
    ):
        self.session, self.box, self.task = session, box, task
        self.meter = meter
        self.names = {t.name for t in tools}
        self.public = public  # its text is the task's final message
        self.closing = CLOSE_WORK if public else CLOSE_REVIEW
        self.chat = llm.conversation(system, tools)
        self.chat.user(task)

    def left(self) -> float:
        left = self.session.time_left()
        return float("inf") if left is None else left

    def say(self, text: str) -> str:
        text = text.strip()
        if text and self.public:
            self.session.final_message = text
        return text

    async def run(self, floor: float) -> str:
        """Works until the model answers, or until `floor` seconds are left."""
        nudges, head = 0, ""
        while True:
            try:
                reply = await self.complete(floor)
            except OutOfTime as exc:
                return await self.finish(str(exc), floor)
            text = self.say(head + reply.text)
            if reply.calls:
                nudges, head = 0, ""
                await self.act(reply, floor)
                if reply.input_tokens + reply.output_tokens > COMPACT_AT_TOKENS:
                    await self.compact(floor)
                continue
            if reply.stop == "end" and reply.text.strip():
                return text
            nudges += 1
            if nudges > 3:
                return text
            if reply.stop == "length":
                head = head + reply.text
                self.chat.user(
                    "Your reply was cut off at the output limit. Continue where it "
                    "stopped, and put long content in files."
                )
            else:
                self.chat.user(f"Continue. When you are done: {self.closing}")

    async def act(self, reply: llm.Reply, floor: float) -> None:
        if reply.stop == "length":  # only the last call can be incomplete
            last = reply.calls[-1]
            last.arguments = None
            last.error = "your reply hit the output limit; write large files in parts"
        results = []
        self.box.images = []
        for call in reply.calls:
            started = time.monotonic()
            before = len(self.box.images)
            try:
                results.append((call, await self.box.run(call, self.names, floor)))
            finally:
                self.meter.tool(time.monotonic() - started)
            call.images = self.box.images[before:]
        if self.left() != float("inf"):
            call, text = results[-1]
            minutes = max(0, int(self.left() // 60))
            results[-1] = (call, f"{text}\n[{minutes} minutes left in total]")
        self.chat.results(results)

    async def finish(self, why: str, floor: float) -> str:
        """Asks for the answer without tools, in what `floor` had reserved."""
        self.chat.user(f"{why} Stop working now. {self.closing}")
        try:
            reply = await self.complete(max(5.0, floor / 3), "closing")
            return self.say(reply.text) or self.session.final_message
        except (OutOfTime, ModelError) as exc:
            await self.session.log(f"no final summary: {exc}")
            text = self.chat.partial.strip()
            return text or (self.session.final_message if self.public else "")

    async def attempt(self, kind: str, limit: float | None) -> llm.Reply:
        """Makes one attempt at a model call and counts it, however it ends."""
        started, reply = time.monotonic(), None
        try:
            reply = await asyncio.wait_for(self.chat.call(kind == "turn"), limit)
            return reply
        finally:
            self.meter.model(kind, time.monotonic() - started, reply)

    async def complete(self, floor: float, kind: str = "turn") -> llm.Reply:
        """Makes one model call, retrying while more than `floor` seconds remain.

        `kind` is `turn`, or `notes` or `closing`, which may not use tools.
        """
        waits = iter(RETRY_WAITS)
        if PATIENT_RETRY and self.left() != float("inf"):
            waits = itertools.chain(RETRY_WAITS, itertools.repeat(RETRY_WAITS[-1]))
        while True:
            left = self.left() - floor
            if left <= 0:
                raise OutOfTime("Time is almost up.")
            try:
                reply = await self.attempt(kind, None if left == float("inf") else left)
            except asyncio.TimeoutError:
                raise OutOfTime("Time is almost up.") from None
            except ModelError as exc:
                await self.session.log(f"model call failed ({exc.kind}): {str(exc)[:500]}")
                if exc.kind == "context" and len(self.chat.messages) > 1:
                    self.restart(
                        "(They could not be written. Look at the files in the "
                        "working directory to see how far the work got.)"
                    )
                    continue
                if exc.kind == "request" and self.chat.adapt(str(exc)):
                    continue
                wait = next(waits, None) if exc.kind == "retry" else None
                if wait is None:
                    raise
                if self.left() - floor <= wait:
                    raise OutOfTime("Time is almost up.") from exc
                self.meter.waited(wait)
                await asyncio.sleep(wait)
                continue
            await self.session.usage(
                llm.MODEL, reply.input_tokens, reply.output_tokens, reply.cached_tokens
            )
            return reply

    async def compact(self, floor: float) -> None:
        """Replaces the whole conversation with the task and the model's notes.

        The notes are asked for at the end of the full conversation, so that
        call reads it from the cache.
        """
        self.chat.user(NOTES)
        try:
            reply = await self.complete(floor, "notes")
        except OutOfTime:
            return  # the loop wraps up next; the conversation is still whole
        if reply.text.strip():
            self.restart(reply.text)
            await self.session.log("context: replaced the conversation with notes")

    def restart(self, notes: str) -> None:
        log = self.box.trial_log() if self.public else ""
        self.chat.restart(
            f"{self.task}\n\n---\nYou have already worked on this task; the earlier "
            f"conversation was cleared to save context. Your notes:\n{notes}"
            + (f"\n\n{log}" if log else "")
        )


async def ask_again(worker: Agent, message: str, floor: float) -> str:
    """Hands the finished work back to the worker once; returns its new answer."""
    worker.chat.user(message)
    try:
        return await worker.run(floor)
    except ModelError as exc:
        await worker.session.log(f"follow-up stopped: {exc}")
        return ""


async def settle_delivery(worker: Agent, floor: float) -> str:
    """Has the worker check its delivery, and repeats its check on the result."""
    box, answer = worker.box, ""
    for _ in range(DELIVERY_ROUNDS):
        if worker.left() - floor < 120:
            break
        if box.delivery is None:
            message = CHECK_MISSING
        else:
            try:
                passed, report = await box.check_delivery(floor, **box.delivery)
            except (TypeError, ValueError, AttributeError, taskbridge.TaskError) as exc:
                passed, report = False, f"It could not run: {exc}"
            await worker.session.log(f"delivery check: {'ok' if passed else 'problems'}")
            if passed:
                break
            message = CHECK_FAILED.format(report=clip(report, 6000))
        answer = await ask_again(worker, message, floor) or answer
    return answer


async def solve(session: taskbridge.Session, meter: telemetry.Telemetry) -> str:
    """Runs one task and returns its final message."""
    total = session.time_left()
    print(
        f"task: model {llm.MODEL} via {llm.API_STYLE}, effort {llm.EFFORT}, "
        f"{len(session.mcp_servers)} MCP server(s)",
        file=sys.stderr,
        flush=True,
    )
    box = Toolbox(session, meter)
    await box.connect()
    wrap_up = WRAP_UP_SEC if total is None else min(WRAP_UP_SEC, total / 4)
    rounds = VERIFY_ROUNDS if total is None or total >= MIN_CHECK_SEC else 0
    kept = CHECK_SHARE * (total or 0) if rounds else 0.0

    worker = Agent(
        session,
        box,
        WORKER.format(
            workdir=session.workdir,
            mcp=box.mcp_prompt,
            minutes="unlimited" if total is None else int(total // 60),
        ),
        READ_TOOLS
        + [VISION_TOOL] * VISION
        + WRITE_TOOLS
        + [DELIVERY_TOOL] * DELIVERY_CHECK
        + [EXPERIMENT_TOOL] * EXPERIMENT_LOG
        + box.mcp_tools,
        session.instruction,
        public=True,
        meter=meter,
    )
    meter.phase("worker/work")
    answer = await worker.run(wrap_up + kept)
    if FINAL_CHECK and worker.left() - wrap_up - kept >= 120:
        meter.phase("worker/final-check")
        again = FINAL.format(task=session.instruction)
        answer = await ask_again(worker, again, wrap_up + kept) or answer
    if DELIVERY_CHECK:
        meter.phase("worker/delivery-check")
        answer = await settle_delivery(worker, wrap_up + kept) or answer
    for _ in range(rounds):
        # half of what is left past the wrap-up is for the fixes
        spare = worker.left() - wrap_up
        if spare < 120:
            break
        floor = 0.0 if spare == float("inf") else wrap_up + spare / 2
        checker = Agent(
            session,
            box,
            CHECKER.format(workdir=session.workdir, mcp=box.mcp_prompt),
            READ_TOOLS + [VISION_TOOL] * VISION + box.mcp_tools,
            REVIEW.format(task=session.instruction, answer=answer or "(none)"),
            public=False,
            meter=meter,
        )
        meter.phase("checker/review")
        try:
            gaps = await checker.run(floor)
        except ModelError as exc:
            await session.log(f"review failed: {exc}")
            break
        await session.log(f"review: {gaps[:2000]}")
        if not gaps or re.fullmatch(r"\W*PASS\W*", gaps):
            break
        meter.phase("worker/fix")
        worker.chat.user(FIX.format(gaps=gaps))
        try:
            answer = await worker.run(wrap_up) or answer
        except ModelError as exc:
            await session.log(f"fixes stopped: {exc}")
            break
    return answer or session.final_message
