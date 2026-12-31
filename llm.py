"""Model backends: OpenAI Chat Completions (Gemini and others) and Anthropic.

Both keep the conversation in their provider's own format and only ever append
to it. Gemini needs its thought signatures back intact, and Claude ties each
thinking block to the exact turns before it, so an edited turn can cost a 400
and always costs the prompt cache. `restart` is the only way to shrink one.

The streaming accumulator for Chat Completions is adapted from the
`custom-openai` sample of the PLE repository (Copyright 2026 Google LLC,
Apache-2.0).
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
from typing import Any

try:
    import anthropic
except ModuleNotFoundError:
    anthropic = None

try:
    import openai
except ModuleNotFoundError:
    openai = None

MODEL = os.environ.get("MODEL_NAME", "")
IS_CLAUDE = "claude" in MODEL.lower()
EFFORT = os.environ.get("REASONING_EFFORT") or ("max" if IS_CLAUDE else "high")
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "64000"))
# "anthropic" or "chat"; by default Claude uses its native endpoint if there is one
API_STYLE = os.environ.get("MODEL_API_STYLE") or (
    "anthropic" if IS_CLAUDE and os.environ.get("ANTHROPIC_BASE_URL") else "chat"
)
# the evaluator's own proxy allows 30 minutes of silence; max effort needs it
CALL_TIMEOUT_SEC = 1800
CACHE = {"cache_control": {"type": "ephemeral"}}
CONTEXT_FULL = re.compile(
    r"context.?(length|window|size|limit)|maximum context|too many tokens"
    r"|prompt is too long|(input|prompt|request|messages?)\b[^.]{0,40}(too long|exceed)"
    r"|exceed[^.]{0,40}(token|context)",
    re.I,
)
UNSUPPORTED = re.compile(
    r"unsupported|unrecogni[sz]ed|unknown|not supported|does not support"
    r"|not (allowed|permitted)|extra (inputs|fields)|unexpected",
    re.I,
)

REQUEST_FIELDS = re.compile(
    r"\b(?:tool_choice|tool_use|tool_result|tool_call_id|tools|thought_signature|signature"
    r"|thinking|cache_control|reasoning_effort|effort|max_tokens|max_completion_tokens"
    r"|temperature|image_url)\b"
)
NO_IMAGE = "[image removed: the model could not read it]"


class ModelError(Exception):
    """A failed model call. `kind` is `retry`, `context`, `request` or `fatal`."""

    def __init__(self, kind: str, message: str, status: int | None = None, code: str = ""):
        super().__init__(message)
        self.kind, self.status, self.code = kind, status, code

    def brief(self) -> str:
        """The failure without the provider's message, which may quote the task."""
        parts = [self.kind, f"HTTP {self.status}" if self.status else ""]
        parts += re.findall(r"\b[a-zA-Z]+(?:_[a-zA-Z]+)+\b", self.code)
        parts += sorted(set(REQUEST_FIELDS.findall(str(self))))
        return " ".join(filter(None, parts))


@dataclasses.dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclasses.dataclass
class Image:
    mime: str
    data: str  # base64


@dataclasses.dataclass
class Call:
    id: str
    name: str
    arguments: dict[str, Any] | None
    error: str = ""  # why it must not run
    images: list[Image] = dataclasses.field(default_factory=list)  # its result's


@dataclasses.dataclass
class Reply:
    text: str = ""
    calls: list[Call] = dataclasses.field(default_factory=list)
    stop: str = "end"  # end | tools | length | refusal
    input_tokens: int = 0  # all of it, cache reads and writes included
    output_tokens: int = 0
    cached_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0  # the part of output_tokens, where reported
    unassigned_tokens: int = 0  # in the provider's total but in neither count


def classify(status: int | None, message: str, code: str = "") -> ModelError:
    """Maps a provider's error to a `ModelError`."""
    code_text = str(code or "")
    context_code = re.search(
        r"context.{0,12}(length|window)|context_length_exceeded"
        r"|model_context_window_exceeded",
        code_text,
        re.I,
    )
    if (
        context_code
        or (CONTEXT_FULL.search(message) and status in (None, 200, 400, 413))
    ):
        return ModelError("context", message, status, code_text)
    if status == 400 or "invalid" in code or code == "context_length_exceeded":
        return ModelError("request", message, status, code_text)
    if status in (None, 200, 408, 409, 429) or status >= 500:
        return ModelError("retry", message, status, code_text)
    return ModelError("fatal", message, status, code_text)


class Backend:
    """One conversation. Subclasses hold `messages` in their API's format."""

    def __init__(self, system: str, tools: list[Tool]):
        self.system = system
        self.tools = tools
        self.messages: list[dict[str, Any]] = []
        self.partial = ""  # text of the call in flight, for a call cut off by the clock
        self.max_output = MAX_OUTPUT_TOKENS
        self.effort: str | None = EFFORT

    def user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def restart(self, text: str) -> None:
        """Starts over from one user message; no earlier turn survives."""
        self.messages = []
        self.user(text)

    def results(self, results: list[tuple[Call, str]]) -> None:
        raise NotImplementedError

    async def call(self, allow_tools: bool = True) -> Reply:
        """Makes one model call and appends the reply. Raises `ModelError`."""
        raise NotImplementedError

    def drop_images(self) -> bool:
        """Replaces every image by a note. Returns False if there was none."""

        def clean(blocks: list[Any]) -> list[Any]:
            out = []
            for b in blocks:
                kind = b.get("type") if isinstance(b, dict) else None
                if kind in ("image", "image_url"):
                    out.append({"type": "text", "text": NO_IMAGE})
                elif kind == "tool_result" and isinstance(b.get("content"), list):
                    out.append({**b, "content": clean(b["content"])})
                else:
                    out.append(b)
            return out

        changed = False
        for m in self.messages:
            if m["role"] == "user" and isinstance(m["content"], list):
                kept = clean(m["content"])
                changed |= kept != m["content"]
                m["content"] = kept
        return changed

    def adapt(self, message: str) -> bool:
        """Changes the request after a 400. Returns False if nothing changed."""
        if re.search(r"image|media.?type|multimodal", message, re.I) and self.drop_images():
            return True
        if self.effort and re.search(r"effort", message, re.I):
            self.effort = None
            return True
        if (
            re.search(r"max_?(completion_)?tokens|output tokens", message, re.I)
            and not UNSUPPORTED.search(message)
            and self.max_output > 4096
        ):
            self.max_output //= 2
            return True
        return False


# --- OpenAI Chat Completions -------------------------------------------------

CALL_FIELDS = {"index", "id", "type", "function"}
FUNCTION_FIELDS = {"name", "arguments"}
DELTA_FIELDS = {
    "role", "content", "tool_calls", "function_call", "refusal", "audio",
    "annotations", "reasoning_content", "reasoning",
}


def extra_fields(part: Any, known: set[str]) -> dict[str, Any]:
    """Returns the provider's own fields, such as Gemini's thought signatures."""
    model_extra = getattr(part, "model_extra", None)
    if not isinstance(model_extra, dict):
        model_extra = {}
    fields = dict(model_extra)
    if isinstance(part, dict):
        nested_extra = part.get("model_extra")
        if isinstance(nested_extra, dict):
            fields.update(nested_extra)
        fields.update({
            k: v
            for k, v in part.items()
            if k not in known and k != "model_extra"
        })
    else:
        try:
            fields.update({
                k: v
                for k, v in vars(part).items()
                if k not in known and k != "model_extra"
            })
        except TypeError:
            pass
    return {k: v for k, v in fields.items() if k not in known and v is not None}


def merged(old: Any, new: Any, key: str = "") -> Any:
    """Joins a provider field over stream chunks."""
    if key == "thinking_blocks" and isinstance(new, list):
        return join_thinking(old if isinstance(old, list) else [], new)
    if isinstance(old, dict) and isinstance(new, dict):
        return {**old, **{k: merged(old.get(k), v, k) for k, v in new.items()}}
    if isinstance(old, list) and isinstance(new, list):
        return old + new
    return new


def join_thinking(blocks: list[Any], new: list[Any]) -> list[dict[str, Any]]:
    """Joins the pieces of Claude's thinking blocks; a signature ends a block."""
    out = [dict(b) for b in blocks]
    for b in new:
        if not isinstance(b, dict):
            continue
        last = out[-1] if out else None
        if (
            last is None
            or last.get("signature")
            or last.get("data")
            or b.get("data")
            or last.get("type") != b.get("type")
        ):
            out.append(dict(b))
            continue
        last["thinking"] = (last.get("thinking") or "") + (b.get("thinking") or "")
        if b.get("signature"):
            last["signature"] = b["signature"]
    return out


def keep_signed(message: dict[str, Any], keep: bool = True) -> None:
    """Drops thinking blocks without a signature (all of them if not `keep`)."""
    holders = [message, message.get("provider_specific_fields")]
    for holder in holders:
        if isinstance(holder, dict) and isinstance(holder.get("thinking_blocks"), list):
            holder["thinking_blocks"] = [
                b
                for b in holder["thinking_blocks"]
                if keep and isinstance(b, dict) and (b.get("signature") or b.get("data"))
            ]


class ChatBackend(Backend):
    """Gemini and any other model behind /chat/completions."""

    def __init__(self, system: str, tools: list[Tool]):
        super().__init__(system, tools)
        self.client = openai.AsyncOpenAI(
            base_url=os.environ.get("MODEL_BASE_URL"),
            api_key=os.environ.get("MODEL_API_KEY") or "none",
            max_retries=0,
            timeout=CALL_TIMEOUT_SEC,
        )
        self.limit_name = "max_completion_tokens"

    def results(self, results: list[tuple[Call, str]]) -> None:
        for call, text in results:
            self.messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": text}
            )
        # a tool message holds text only, so the images follow in a user message
        images = [
            {"type": "image_url", "image_url": {"url": f"data:{i.mime};base64,{i.data}"}}
            for call, _ in results
            for i in call.images
        ]
        if images:
            note = {"type": "text", "text": "Images from the tool results, in order:"}
            self.messages.append({"role": "user", "content": [note, *images]})

    def request(self) -> list[dict[str, Any]]:
        messages = [{"role": "system", "content": self.system}, *self.messages]
        if IS_CLAUDE:
            for i in {0, len(messages) - 1}:
                content = messages[i].get("content")
                if isinstance(content, str) and content:
                    block = {"type": "text", "text": content, **CACHE}
                    messages[i] = {**messages[i], "content": [block]}
                elif isinstance(content, list) and content:
                    blocks = [*content[:-1], {**content[-1], **CACHE}]
                    messages[i] = {**messages[i], "content": blocks}
        return messages

    async def call(self, allow_tools: bool = True) -> Reply:
        self.partial = ""
        try:
            return await self._call(allow_tools)
        except Exception as exc:
            if openai is not None and isinstance(exc, openai.APIStatusError):
                error = classify(exc.status_code, str(exc))
                error.code = f"{exc.type} {exc.code}"  # for the log only
                raise error from exc
            if openai is not None and isinstance(exc, openai.APIError):
                code = f"{getattr(exc, 'type', '')} {getattr(exc, 'code', '')}"
                raise classify(None, str(exc), code) from exc
            raise

    async def _call(self, allow_tools: bool) -> Reply:
        options: dict[str, Any] = {self.limit_name: self.max_output}
        if self.effort:
            options["reasoning_effort"] = self.effort
        if self.tools:
            # the tools stay in every request: they come first in the cached prefix
            options["tools"] = [
                {"type": "function", "function": dataclasses.asdict(t)}
                for t in self.tools
            ]
            options["tool_choice"] = "auto" if allow_tools else "none"
        stream = await self.client.chat.completions.create(
            model=MODEL,
            messages=self.request(),
            stream=True,
            stream_options={"include_usage": True},
            **options,
        )
        reply, finish, reasoning = Reply(), None, ""
        extra: dict[str, Any] = {}
        calls: list[dict[str, Any]] = []
        async for chunk in stream:
            if chunk.usage:
                reply.input_tokens = chunk.usage.prompt_tokens or 0
                reply.output_tokens = chunk.usage.completion_tokens or 0
                details = getattr(chunk.usage, "prompt_tokens_details", None)
                reply.cached_tokens = getattr(details, "cached_tokens", 0) or 0
                reply.cache_write_tokens = getattr(details, "cache_write_tokens", 0) or 0
                details = getattr(chunk.usage, "completion_tokens_details", None)
                reply.reasoning_tokens = getattr(details, "reasoning_tokens", 0) or 0
                counted = reply.input_tokens + reply.output_tokens
                total = chunk.usage.total_tokens or 0
                reply.unassigned_tokens = max(0, total - counted)
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            finish = chunk.choices[0].finish_reason or finish
            reply.text += delta.content or ""
            self.partial = reply.text
            reasoning += (
                getattr(delta, "reasoning_content", None)
                or getattr(delta, "reasoning", None)
                or ""
            )
            extra = merged(extra, extra_fields(delta, DELTA_FIELDS))
            for part in delta.tool_calls or []:
                self._add(calls, part)
        if finish is None:
            raise ModelError("retry", "the stream ended without a finish reason")
        if str(finish or "") == "model_context_window_exceeded":
            raise ModelError("context", "model_context_window_exceeded")

        message = {**extra, "role": "assistant", "content": reply.text or None}
        if reasoning:
            message["reasoning_content"] = reasoning
        wire = []
        for c in calls:
            call = Call(c["id"] or f"call_{len(self.messages)}_{len(wire)}", c["name"], None)
            try:
                call.arguments = json.loads(c["arguments"] or "{}")
                if not isinstance(call.arguments, dict):
                    raise ValueError("not an object")
            except ValueError as exc:
                call.arguments = None
                call.error = f"the arguments are not a valid JSON object ({exc})"
            reply.calls.append(call)
            wire.append({
                **c["extra"],
                "id": call.id,
                "type": "function",
                "function": {
                    **c["function_extra"],
                    "name": call.name,
                    # broken JSON sent back would be a 400 on every later call
                    "arguments": c["arguments"] if call.arguments else "{}",
                },
            })
        if wire:
            message["tool_calls"] = wire
        keep_signed(message)
        if reply.text or wire:
            self.messages.append(message)
        if finish == "length":
            reply.stop = "length"
        elif finish == "content_filter":
            reply.stop = "refusal"
        elif reply.calls:
            reply.stop = "tools"
        return reply

    @staticmethod
    def _add(calls: list[dict[str, Any]], part: Any) -> None:
        """Adds one streamed piece of a tool call to the call it belongs to.

        An id decides.  An index is only a hint: parallel calls often share
        index 0, so a name after complete arguments starts another call.  A
        piece with neither id nor name always continues an earlier call.
        """
        def field(obj: Any, name: str, default: Any = None) -> Any:
            if isinstance(obj, dict):
                return obj.get(name, default)
            return getattr(obj, name, default)

        def complete(text: str) -> bool:
            try:
                return isinstance(json.loads(text), (dict, list))
            except ValueError:
                return False

        index = field(part, "index")
        call_id = field(part, "id") or ""
        if not isinstance(call_id, str):
            call_id = str(call_id)
        function = field(part, "function")
        function_name = field(function, "name") or ""
        if not isinstance(function_name, str):
            function_name = str(function_name)
        arguments = field(function, "arguments") or ""
        if not isinstance(arguments, str):
            arguments = str(arguments)

        target = None
        if call_id:
            target = next((c for c in calls if c["id"] == call_id), None)
        else:
            same = [c for c in calls if c["index"] == index]
            last = same[-1] if same else None
            if not function_name:
                target = last or (calls[-1] if calls else None)
            elif last and (
                not last["name"]
                or last["name"] == function_name
                and not (arguments and complete(last["arguments"]))
            ):
                target = last
        if target is None:
            target = {
                "index": index, "id": call_id, "name": "", "arguments": "",
                "extra": {}, "function_extra": {},
            }
            calls.append(target)
        target["extra"] = merged(target["extra"], extra_fields(part, CALL_FIELDS))
        if function:
            target["name"] = target["name"] or function_name
            if target["arguments"].strip() == "{}" and arguments.lstrip()[:1] == "{":
                target["arguments"] = ""  # it only held the place of the real ones
            target["arguments"] += arguments
            target["function_extra"] = merged(
                target["function_extra"], extra_fields(function, FUNCTION_FIELDS)
            )

    def adapt(self, message: str) -> bool:
        if (
            self.limit_name == "max_completion_tokens"
            and "max_completion_tokens" in message
            and UNSUPPORTED.search(message)
        ):
            self.limit_name = "max_tokens"
            return True
        if IS_CLAUDE and "signature" in message:
            before = json.dumps(self.messages)
            for m in self.messages:
                keep_signed(m, keep=False)
            return json.dumps(self.messages) != before
        return super().adapt(message)


# --- Anthropic Messages ------------------------------------------------------


class AnthropicBackend(Backend):
    """Claude behind its native /v1/messages endpoint."""

    def __init__(self, system: str, tools: list[Tool]):
        super().__init__(system, tools)
        self.client = anthropic.AsyncAnthropic(
            base_url=os.environ.get("ANTHROPIC_BASE_URL"),
            api_key=os.environ.get("ANTHROPIC_API_KEY")
            or os.environ.get("MODEL_API_KEY")
            or "none",
            max_retries=0,  # the harness retries within the task's time budget
            timeout=CALL_TIMEOUT_SEC,
        )

    def user(self, text: str) -> None:
        # blocks, so that the cache mark never changes a message's shape
        self.messages.append(
            {"role": "user", "content": [{"type": "text", "text": text}]}
        )

    def results(self, results: list[tuple[Call, str]]) -> None:
        # the results of parallel calls belong in one message
        self.messages.append({
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": text if not call.images else [
                        {"type": "text", "text": text},
                        *(
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": i.mime,
                                    "data": i.data,
                                },
                            }
                            for i in call.images
                        ),
                    ],
                }
                for call, text in results
            ],
        })

    def request(self) -> list[dict[str, Any]]:
        *earlier, last = self.messages
        *blocks, block = last["content"]
        return [*earlier, {**last, "content": [*blocks, {**block, **CACHE}]}]

    async def call(self, allow_tools: bool = True) -> Reply:
        self.partial = ""
        try:
            return await self._call(allow_tools)
        except Exception as exc:
            if anthropic is not None and isinstance(exc, anthropic.APIStatusError):
                raise classify(exc.status_code, str(exc), str(exc.type or "")) from exc
            if anthropic is not None and isinstance(exc, anthropic.APIError):
                raise ModelError("retry", str(exc)) from exc
            if isinstance(exc, ValueError):
                raise ModelError("retry", f"unreadable tool input: {exc}") from exc
            raise

    async def _call(self, allow_tools: bool) -> Reply:
        options: dict[str, Any] = {}
        if self.effort:
            options["output_config"] = {"effort": self.effort}
        if self.tools:
            # the tools stay in every request: they come first in the cached prefix
            options["tools"] = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in self.tools
            ]
            options["tool_choice"] = {"type": "auto" if allow_tools else "none"}
        async with self.client.messages.stream(
            model=MODEL,
            max_tokens=self.max_output,
            system=[{"type": "text", "text": self.system, **CACHE}],
            messages=self.request(),
            **options,
        ) as stream:
            async for text in stream.text_stream:
                self.partial += text
            message = await stream.get_final_message()
        if message.stop_reason is None:
            raise ModelError("retry", "the stream ended without a stop reason")

        usage = message.usage
        cached = usage.cache_read_input_tokens or 0
        written = usage.cache_creation_input_tokens or 0
        details = getattr(usage, "output_tokens_details", None)
        reply = Reply(
            text="".join(b.text for b in message.content if b.type == "text"),
            calls=[
                Call(b.id, b.name, b.input)
                if isinstance(b.input, dict)
                else Call(b.id, b.name, None, "the arguments are not a JSON object")
                for b in message.content
                if b.type == "tool_use"
            ],
            input_tokens=(usage.input_tokens or 0)
            + cached
            + written,
            output_tokens=usage.output_tokens or 0,
            cached_tokens=cached,
            cache_write_tokens=written,
            reasoning_tokens=getattr(details, "thinking_tokens", 0) or 0,
        )
        if message.stop_reason == "refusal":
            # may end in half a tool call, so it never enters the history
            reply.stop, reply.calls = "refusal", []
            return reply
        if message.stop_reason == "model_context_window_exceeded":
            raise ModelError("context", "model_context_window_exceeded")
        if message.stop_reason == "max_tokens":
            reply.stop = "length"
        elif reply.calls:
            reply.stop = "tools"
        if reply.text or reply.calls:
            self.messages.append({"role": "assistant", "content": message.content})
        return reply

    def adapt(self, message: str) -> bool:
        if "signature" in message:
            changed = False
            for m in self.messages:
                if m["role"] != "assistant":
                    continue
                kept = [
                    b
                    for b in m["content"]
                    if b.type not in ("thinking", "redacted_thinking")
                ]
                changed |= len(kept) != len(m["content"])
                m["content"] = kept
            return changed
        return super().adapt(message)


def conversation(system: str, tools: list[Tool]) -> Backend:
    """Starts a conversation with the submission's model."""
    kind = AnthropicBackend if API_STYLE == "anthropic" else ChatBackend
    return kind(system, tools)

