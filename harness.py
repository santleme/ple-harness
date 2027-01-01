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

VERIFY_ROUNDS = int(os.environ.get("VERIFY_ROUNDS", "0"))
# Each off unless its variable is 1 (see experiments.md)
FINAL_CHECK = os.environ.get("FINAL_CHECK") == "1"
VISION = os.environ.get("VISION") == "1"
STOP_ON_DELIVERY = os.environ.get("STOP_ON_DELIVERY") == "1"
WORK_SEC = 60 * int(os.environ.get("WORK_MINUTES", "40"))  # for the work itself
REVISE_SEC = 900  # for a review, and for each time finished work is handed back
GRACE_SEC = 900  # a reply already being written may run this far past its step
COMMAND_SEC = 120  # a command gets at least this, even at the end of its step
DELIVERY_ROUNDS = 2  # times a missing deliverable is handed back
DELIVERY_SEC = 600  # kept for that, on tasks long enough to be reviewed
RESCUES = 2  # conversations restarted after a request the provider refuses
COMPACT_AT_TOKENS = int(os.environ.get("COMPACT_AT_TOKENS", "150000"))
TOOL_RESULT_CHARS = 30_000
# MCP tools beyond this go behind mcp_find / mcp_call instead of in every request
DIRECT_MCP_CHARS, DIRECT_MCP_TOOLS = 40_000, 100
WRAP_UP_SEC = 180  # kept for the final summary; a quarter of a short task
MIN_CHECK_SEC = 900  # tasks shorter than this are not reviewed
CHECK_SHARE = 0.2  # of the time, kept for the review and its fixes
MIN_WORK_SEC = 60  # leave enough time to make useful progress on short tasks
RETRY_WAITS = (5, 15, 30, 60, 120)  # the last one repeats until the time runs out
START_MARK = "/tmp/.ple-start"  # files newer than this one are the agent's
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
task asks for. {when}
- Produce office and binary formats with code, so they are real files.
- Before you finish, open every deliverable again and check that it is complete \
and agrees with your calculations.
- You have about {minutes} minutes; the time left follows your tool results.

When the work is done, answer without calling a tool: a short summary of what \
you delivered (the path of each file) and the key results. That answer is \
graded together with your files."""

IMPROVE = "Write it early, then improve it."
ONCE = """\
Your work ends by itself, with no further tool call, as soon as every file the \
task names is in its place and opens. So build and check them under /tmp, make \
anything the task asks for without naming a file first, and put the named files \
in place last, all in one command, when they are complete. Do that as soon as \
they meet the task; do not polish."""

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

UNDELIVERED = """\
Your files were looked for on disk, and this was found:

{problems}

Produce now whatever the task asks for that is missing or broken, with the work \
you already have, and improve it afterwards. A name that is only an example or \
a placeholder needs nothing. Then answer again with the complete final summary; \
it replaces the earlier one and must not mention this message."""

FINAL = """\
Before this is final, go back to the task:
<task>
{task}
</task>

Open your delivered files as they are on disk and read them as the person who \
will act on them. Then correct the files themselves where any of this fails:
- Each thing the task asks for is answered in the deliverable in plain words, \
with its source. The reader never has to infer a conclusion from numbers.
- Each finding says what explains it, what it does and does not establish, and \
everything it affects, both work already done and work still planned. Say also \
what it leaves unaffected.
- When the task, or a procedure that applies to it, calls for a record, an \
identifier, an approval or a value that is not in the files, the deliverable \
says that it is missing and what stays open because of it. Nothing is assumed \
in its place.
- What the documents settle is decided, without passing it on to someone. Only \
what they do not settle is referred, with what is needed to close it.
- If you corrected an input, every later step of the procedure was applied again \
with the corrected value.
- If a deliverable lists requirements with their sources, open every clause and \
table you applied again and compare. Each value it states has its own row, also \
the ones that do not govern and the coefficients behind a result you took from a \
table; split a row that holds several. No row gives a value its source does not state, or cites a superseded \
document. If the task limits the rows, count them, stay within \
the limit, and put those that bind the design first.

Add nothing the files do not support, and leave alone what is already right. \
Then answer again with the complete final summary; it replaces the earlier one \
and must not mention this check."""

PACKED = """

These rows of your list of requirements were found to state several values at \
once. Where they are separate limits, give each its own row with the same \
document and clause, and drop any number that the clause itself does not state. \
If the task caps the number of rows, stay under it:
{rows}"""

NOTES = """\
This conversation is about to be cleared to save context. Write the notes you \
need to continue without it: what you found in the files, every file you created \
or changed (path and state), the numbers and decisions so far, and what remains \
to do. Be specific. The task's text will be kept."""
NO_NOTES = """\
(They could not be written. Look at the files in the working directory to see \
how far the work got.)"""


def spec(name: str, description: str, required: list[str], **properties: Any) -> Tool:
    schema = {"type": "object", "properties": properties, "required": required}
    return Tool(name, description, schema)


def time_budget(total: float | None) -> tuple[float, float, float, float, float, int]:
    """Allocate task time to work, delivery, checks, and the final wrap-up."""
    configured_rounds = max(0, VERIFY_ROUNDS)
    if total is None:
        wrap_up, kept, settle = WRAP_UP_SEC, 0.0, 0.0
        floor = wrap_up
        return wrap_up, kept, settle, floor, max(0.0, WORK_SEC), configured_rounds

    total = max(0.0, total)
    wrap_up = min(WRAP_UP_SEC, total / 4)
    settle = DELIVERY_SEC if total >= MIN_CHECK_SEC else 0.0
    minimum_work = min(MIN_WORK_SEC, max(0.0, total - wrap_up))
    available_for_checks = max(0.0, total - wrap_up - settle - minimum_work)
    rounds = (
        configured_rounds
        if total >= MIN_CHECK_SEC and available_for_checks >= 120
        else 0
    )
    kept = min(CHECK_SHARE * total, available_for_checks) if rounds else 0.0
    floor = wrap_up + kept + settle
    work = min(max(0.0, WORK_SEC), max(0.0, total - floor))
    return wrap_up, kept, settle, floor, work, rounds


TEXT = {"type": "string"}
READ_TOOLS = [
    spec(
        "bash",
        "Run a bash command and return its exit code and output. Each call is a "
        "new shell in the working directory: only files persist between calls. "
        f"Past {TOOL_RESULT_CHARS} characters the middle of the output is left out "
        "and the result says where to read it.",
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


class Toolbox:
    """Runs tool calls in the task container and on the task's MCP servers."""

    def __init__(self, session: taskbridge.Session, meter: telemetry.Telemetry):
        self.session = session
        self.mcp: dict[str, tuple[taskbridge.MCPClient, dict[str, Any]]] = {}
        self.mcp_tools: list[Tool] = []
        self.mcp_prompt = ""
        self.meter = meter
        self.images: list[llm.Image] = []  # shown by the call that is running
        self.given: set[str] | None = None  # named files there at the start
        self.package = False  # it asks for data or drawings, and may stop early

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
                await self.session.log(f"MCP server {label}: {type(exc).__name__}")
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

    async def run(self, call: Call, allowed: set[str], left: float) -> str:
        """Runs one call and returns its result, or `error: ...` as text."""
        name, args = call.name, call.arguments
        if args is None:
            return f"error: {call.error}; send the call again"
        if name not in allowed:
            await self.session.log("call of an unknown tool")
            return f"error: there is no tool named {name}"
        # never the arguments: the rules forbid logging task content
        inner = args.get("tool") if name == "mcp_call" else None
        known = isinstance(inner, str) and inner in self.mcp
        await self.session.log(f"{name} {inner}" if known else name)
        try:
            if name == "mcp_find":
                return await self.fit(self.find(str(args["query"])))
            if name == "mcp_call":
                name, args = str(args["tool"]), args.get("arguments") or {}
                args = json.loads(args) if isinstance(args, str) else args
                if name not in self.mcp:
                    return f"error: no tool named {name!r}; use mcp_find"
            if name in self.mcp:
                client, t = self.mcp[name]
                return await self.fit(
                    self.mcp_text(await client.call_tool(t["name"], args))
                )
            if name == "bash":
                return await self.fit(await self.bash(left, **args))
            text = await getattr(self, name)(**args)
            return await self.fit(text, args["path"] if name == "read_file" else "")
        except (KeyError, TypeError) as exc:
            return f"error: wrong arguments for {name}: {exc}"
        except (taskbridge.TaskError, AttributeError, RuntimeError, ValueError) as exc:
            return f"error: {exc}"

    async def fit(self, text: str, source: str = "") -> str:
        """Cuts the middle out of a long result and says where to read it.

        `source` is the file the text came from; other results are saved to one.
        """
        # half a surrogate pair can be neither saved nor sent to the model
        text = text.encode("utf-8", "replace").decode()
        if len(text) <= TOOL_RESULT_CHARS:
            return text
        head = TOOL_RESULT_CHARS * 2 // 3
        tail = len(text) - (TOOL_RESULT_CHARS - head)
        # whole lines around the cut, unless they are so long that they would
        # bring back much of what is shown here and be cut in the same place
        end = text.find("\n", tail)
        around = (len(text) if end < 0 else end) - (text.rfind("\n", 0, head) + 1)
        by_line = around - (tail - head) <= TOOL_RESULT_CHARS // 10
        if not by_line:
            source = ""  # bytes are counted in a copy: decoding may have changed them
        file = self.path(source or f"/tmp/.ple-output-{time.monotonic_ns()}.txt")
        name = shlex.quote(file)
        if by_line:
            first, last = (text.count("\n", 0, at) + 1 for at in (head, tail))
            where = f"to read them: sed -n '{first},{last}p' {name}"
        else:
            start, size = len(text[:head].encode()), len(text[head:tail].encode())
            where = f"to read them: tail -c +{start + 1} {name} | head -c {size}"
        if not source:
            try:
                await self.session.write_file(file, text)
            except taskbridge.TaskError:
                await self.session.log("long result not saved")
                where = "they were not saved; run it again for less at a time"
        note = f"[... {tail - head} characters cut; {where} ]"
        return f"{text[:head]}\n{note}\n{text[tail:]}"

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

    async def bash(self, left: float, command: str, timeout_sec: int = 120) -> str:
        cap = int(self.session.limits.get("exec_timeout_sec") or 600)
        cap = int(max(1, min(cap, left)))
        timeout = taskbridge.positive_int(timeout_sec, 120, cap)
        result = await self.session.exec(command, timeout)
        note = f" (stopped after {timeout} s)" if result.get("timed_out") else ""
        if result.get("truncated"):  # by the evaluator, so no copy has it all
            note += " (output incomplete: too long; send it to a file and read parts)"
        return f"exit code {result['exit_code']}{note}\n{result['output'] or '(no output)'}"

    async def mark_start(self) -> None:
        await self.session.exec(f": > {START_MARK}", 30)
        if STOP_ON_DELIVERY:
            found = await self.find_files()
            self.given = found[1] if found else None
            if found:
                named = verify_delivery.named_files(self.session.instruction)
                given = {posixpath.basename(p) for p in found[1]}
                self.package = verify_delivery.is_package(named - given)

    async def find_files(self) -> tuple[set[str], set[str]] | None:
        """(new documents, files the task names) on disk; None if unknown."""
        names = verify_delivery.named_files(self.session.instruction)
        found = await self.session.exec(
            verify_delivery.find_command(START_MARK, names, self.session.workdir), 120
        )
        if found["timed_out"]:
            return None
        return verify_delivery.parse_found(found["output"])

    async def delivered(self) -> bool:
        """Whether every file the task names is there and opens.

        At least one must be a file that was not there at the start: a task that
        only edits what it was given shows no sign on disk of being finished.
        """
        if self.given is None:
            return False
        try:
            found = await self.find_files()
            if found is None or not (found[0] & found[1]) - self.given:
                return False
            return not await self.delivery_problems()
        except (taskbridge.TaskError, KeyError, ValueError):
            return False

    async def packed_rows(self) -> list[str]:
        """Rows of a delivered requirements table that hold several values, most first."""
        rows: list[tuple[int, str]] = []
        try:
            found = await self.find_files()
        except (taskbridge.TaskError, KeyError, ValueError):
            found = None
        new, named = found or (set(), set())
        tables = [p for p in new if p.lower().endswith((".csv", ".xlsx", ".zip"))]
        # the files the task names come first
        for path in sorted(tables, key=lambda p: (p not in named, p))[:20]:
            try:
                data = await self.session.read_file(path)
                rows += await asyncio.to_thread(verify_delivery.packed_rows, path, data)
            except (taskbridge.TaskError, KeyError, ValueError):
                await self.session.log("final check: a table could not be read")
        rows.sort(key=lambda item: -item[0])
        return list(dict.fromkeys(r for _, r in rows))[: verify_delivery.MAX_PACKED_ROWS]

    async def delivery_problems(self) -> list[str]:
        """What is wrong with the deliverables on disk, as far as code can tell."""
        names = verify_delivery.named_files(self.session.instruction)
        found = await self.find_files()
        if found is None:
            return []  # nothing is known, so nothing is claimed
        new, known = found
        problems, inside, unread_zip = [], set(), False
        for path in sorted(new & known | {p for p in new if p.endswith(".zip")})[:20]:
            try:
                data = await self.session.read_file(path)
            except taskbridge.TaskError:
                # over 10 MB, or gone since: not checked, which is not a defect
                await self.session.log("delivery: a file could not be read")
                unread_zip |= path.endswith(".zip")
                continue
            problems += await asyncio.to_thread(verify_delivery.inspect, path, data)
            inside |= verify_delivery.members(data)
        present = {posixpath.basename(p) for p in known} | inside
        missing = sorted(names - present)
        if missing and not unread_zip:  # they may be inside it
            problems.append(
                "Named in the task, but not on disk: " + ", ".join(missing[:20])
            )
        if not new:
            problems.append("You have written no document outside /tmp.")
        return problems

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
        self.rescues = 0
        self.deadline = float("inf")  # of the current step, within the task's own
        self.follow_up = False  # an earlier step's answer stands until replaced
        self.stops = False  # whether the first complete delivery ends the work
        self.request = ""  # what it was asked after the task, kept across restarts
        self.chat = llm.conversation(system, tools)
        self.chat.user(task)

    def ask(self, text: str) -> None:
        self.request = text
        self.chat.user(text)

    def allow(self, seconds: float) -> None:
        self.deadline = time.monotonic() + seconds

    def left(self) -> float:
        left = self.session.time_left()
        step = self.deadline - time.monotonic()
        return step if left is None else min(left, step)

    def cut(self, floor: float) -> float:
        """Seconds until a running model call is stopped.

        The step's own end only keeps new calls from starting; one that is
        running gets GRACE_SEC more, but never the task's last `floor` seconds.
        """
        floor = max(0.0, floor)
        step = self.deadline - time.monotonic() + GRACE_SEC
        left = self.session.time_left()
        return max(0.0, (step if left is None else min(left, step)) - floor)

    def command_time(self, floor: float) -> float:
        """Seconds a command may take: the step's, or COMMAND_SEC at its end."""
        floor = max(0.0, floor)
        step = max(self.left() - floor, COMMAND_SEC)
        left = self.session.time_left()
        return max(0.0, step if left is None else min(step, left - floor))

    def say(self, text: str, final: bool) -> str:
        """Keeps `text` as the task's final message.

        One that is not `final` (a remark next to a tool call, a reply cut
        short) is better than nothing, but never replaces an earlier answer.
        """
        text = text.strip()
        if text and self.public and (final or not self.follow_up):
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
            done = reply.stop == "end" and not reply.calls and bool(reply.text.strip())
            text = self.say(head + reply.text, done)
            if reply.calls:
                nudges, head = 0, ""
                await self.act(reply, floor)
                if self.stops and not self.follow_up and await self.box.delivered():
                    await self.session.log("stopped at the first complete delivery")
                    return await self.finish("Your files are in place.", floor)
                if reply.input_tokens + reply.output_tokens > COMPACT_AT_TOKENS:
                    await self.compact(floor)
                continue
            if done:
                return text
            nudges += 1
            if nudges > 3:
                return "" if self.follow_up else text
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
        # in order: a call may use what an earlier one of the same reply wrote
        for call in reply.calls:
            started = time.monotonic()
            before = len(self.box.images)
            try:
                text = await self.box.run(call, self.names, self.command_time(floor))
                results.append((call, text))
            finally:
                self.meter.tool(time.monotonic() - started)
            call.images = self.box.images[before:]
        if self.left() != float("inf"):
            call, text = results[-1]
            minutes = max(0, int((self.left() - floor) // 60))
            results[-1] = (call, f"{text}\n[{minutes} minutes left for this]")
        self.chat.results(results)

    async def finish(self, why: str, floor: float) -> str:
        """Asks for the answer without tools, in what `floor` had reserved.

        Returns "" if a follow-up step gets none, so the earlier answer stands.
        """
        self.ask(f"{why} Stop working now. {self.closing}")
        self.allow(floor)  # the last reply may have used it up
        try:
            reply = await self.complete(max(5.0, floor / 3), "closing")
            done = reply.stop == "end"
            text = self.say(reply.text, done)
            if self.follow_up:
                return text if done else ""
            return text or (self.session.final_message if self.public else "")
        except (OutOfTime, ModelError):
            await self.session.log("no final summary")
            if self.follow_up:
                return ""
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
        if self.session.time_left() is not None:  # the task's own end stops them
            waits = itertools.chain(RETRY_WAITS, itertools.repeat(RETRY_WAITS[-1]))
        while True:
            if self.left() - floor <= 0:
                raise OutOfTime("Time is almost up.")
            limit, started = self.cut(floor), time.monotonic()
            try:
                reply = await self.attempt(kind, None if limit == float("inf") else limit)
            except asyncio.TimeoutError:
                raise OutOfTime("Time is almost up.") from None
            except ModelError as exc:
                await self.session.log(f"model call failed: {exc.brief()}")
                if (
                    exc.kind == "context"
                    and kind != "notes"  # `compact` restarts without them
                    and len(self.chat.messages) > 1
                ):
                    self.restart(NO_NOTES)
                    continue
                if exc.kind == "request" and self.chat.adapt(str(exc)):
                    continue
                if (
                    exc.kind == "request"
                    and kind == "turn"
                    and len(self.chat.messages) > 1
                    and self.rescues < RESCUES
                ):
                    self.rescues += 1
                    self.restart(NO_NOTES)
                    continue
                wait = next(waits, None) if exc.kind == "retry" else None
                if wait is None:
                    raise
                # an outage is not work: neither the failed call nor the wait
                self.deadline += time.monotonic() - started + wait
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
        except ModelError as exc:
            if exc.kind not in ("request", "context"):
                raise
            self.restart(NO_NOTES)
            return
        if reply.text.strip():
            self.restart(reply.text)
            await self.session.log("context: replaced the conversation with notes")

    def restart(self, notes: str) -> None:
        request = f"\n\n---\nWhat you were asked last:\n{self.request}"
        self.chat.restart(
            f"{self.task}\n\n---\nYou have already worked on this task; the earlier "
            f"conversation was cleared to save context. Your notes:\n{notes}"
            f"{request if self.request else ''}"
        )


async def ask_again(worker: Agent, message: str, floor: float) -> str:
    """Hands the finished work back to the worker once; returns its new answer."""
    worker.follow_up = True
    worker.ask(message)
    worker.allow(REVISE_SEC + floor)
    try:
        return await worker.run(floor)
    except ModelError as exc:
        await worker.session.log(f"follow-up stopped: {exc.brief()}")
        return ""
    finally:
        worker.allow(float("inf"))


async def settle_delivery(worker: Agent, floor: float) -> str:
    """Hands the work back while a deliverable is missing or does not open."""
    answer, before = "", None
    for _ in range(DELIVERY_ROUNDS):
        if max(0.0, worker.left() - max(0.0, floor)) < 120:
            break
        try:
            problems = await worker.box.delivery_problems()
        except (taskbridge.TaskError, KeyError, ValueError) as exc:
            await worker.session.log(f"delivery not checked: {type(exc).__name__}")
            break
        await worker.session.log(f"delivery: {len(problems)} problem(s)")
        if not problems or problems == before:  # seen, and left as it is
            break
        before = problems
        message = UNDELIVERED.format(problems="\n".join(f"- {p}" for p in problems))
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
    wrap_up, kept, settle, floor, work, rounds = time_budget(total)
    try:
        await box.mark_start()
    except (taskbridge.TaskError, KeyError, ValueError):
        await session.log("start not marked")

    worker = Agent(
        session,
        box,
        WORKER.format(
            workdir=session.workdir,
            mcp=box.mcp_prompt,
            minutes=int(work // 60),
            when=ONCE if box.package else IMPROVE,
        ),
        READ_TOOLS
        + [VISION_TOOL] * VISION
        + WRITE_TOOLS
        + box.mcp_tools,
        session.instruction,
        public=True,
        meter=meter,
    )
    worker.stops = box.package
    meter.phase("worker/work")
    worker.allow(work + floor)
    answer = await worker.run(floor)
    worker.allow(float("inf"))
    if FINAL_CHECK and worker.left() - floor >= 120:
        meter.phase("worker/final-check")
        again = FINAL.format(task=session.instruction)
        packed = await box.packed_rows()
        await session.log(f"final check: {len(packed)} row(s) with several values")
        if packed:
            again += PACKED.format(rows="\n".join(f"- {r}" for r in packed))
        answer = await ask_again(worker, again, floor) or answer
    meter.phase("worker/delivery")
    answer = await settle_delivery(worker, wrap_up + kept) or answer
    for _ in range(rounds):
        # up to half of what is left past the wrap-up is for the fixes
        spare = worker.left() - wrap_up
        if spare < 120:
            break
        floor = wrap_up + min(REVISE_SEC, spare / 2)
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
        checker.allow(REVISE_SEC + floor)
        try:
            gaps = await checker.run(floor)
        except ModelError as exc:
            await session.log(f"review failed: {exc.brief()}")
            break
        await session.log(f"review: {len(gaps)} characters")
        if not gaps or re.fullmatch(r"\W*PASS\W*", gaps):
            break
        meter.phase("worker/fix")
        fixed = await ask_again(worker, FIX.format(gaps=gaps), wrap_up)
        if not fixed:
            break
        answer = fixed
    return answer or session.final_message
