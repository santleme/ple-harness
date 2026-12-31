"""Focused unit tests for provider parsing and error adaptation."""

from types import SimpleNamespace
import asyncio
import json
import pathlib
import sys
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

anthropic_stub = types.ModuleType("anthropic")
class _AnthropicError(Exception):
    pass
anthropic_stub.APIStatusError = _AnthropicError
anthropic_stub.APIError = _AnthropicError
anthropic_stub.AsyncAnthropic = object
sys.modules.setdefault("anthropic", anthropic_stub)

openai_stub = types.ModuleType("openai")
class _OpenAIError(Exception):
    pass
class _AsyncOpenAI:
    def __init__(self, *args, **kwargs):
        pass
openai_stub.APIStatusError = _OpenAIError
openai_stub.APIError = _OpenAIError
openai_stub.AsyncOpenAI = _AsyncOpenAI
sys.modules.setdefault("openai", openai_stub)

import llm


def part(index=0, call_id=None, name=None, arguments=None, **provider_fields):
    function = {}
    if name is not None:
        function["name"] = name
    if arguments is not None:
        function["arguments"] = arguments
    value = {"index": index, "function": function}
    if call_id is not None:
        value["id"] = call_id
    value.update(provider_fields)
    return value


class StreamedToolCalls(unittest.TestCase):
    def test_distinct_ids_with_duplicate_indices_remain_separate(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, "call_a", "bash", '{"command":"ls"}'))
        llm.ChatBackend._add(calls, part(0, "call_b", "read_file", '{"path":"a"}'))
        self.assertEqual([c["id"] for c in calls], ["call_a", "call_b"])

    def test_missing_ids_merge_argument_fragments(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, name="bash", arguments='{"command":'))
        llm.ChatBackend._add(calls, part(0, arguments='"ls"}'))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "bash")
        self.assertEqual(calls[0]["arguments"], '{"command":"ls"}')

    def test_missing_ids_and_duplicate_indices_keep_different_names(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, name="bash", arguments='{"command":"ls"}'))
        llm.ChatBackend._add(calls, part(0, name="read_file", arguments='{"path":"a"}'))
        self.assertEqual([c["name"] for c in calls], ["bash", "read_file"])

    def test_complete_arguments_for_same_name_start_a_new_call(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, name="bash", arguments='{"command":"ls"}'))
        llm.ChatBackend._add(calls, part(0, name="bash", arguments='{"command":"pwd"}'))
        self.assertEqual(len(calls), 2)

    def test_a_fragment_without_an_index_continues_the_last_call(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, "a", "bash", '{"command":'))
        llm.ChatBackend._add(calls, part(None, arguments='"ls"}'))
        self.assertEqual([c["arguments"] for c in calls], ['{"command":"ls"}'])

    def test_whitespace_after_complete_arguments_is_not_a_call(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, "a", "bash", '{"command":"ls"}'))
        llm.ChatBackend._add(calls, part(0, arguments="\n"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(json.loads(calls[0]["arguments"]), {"command": "ls"})

    def test_an_empty_placeholder_gives_way_to_the_real_arguments(self):
        calls = []
        llm.ChatBackend._add(calls, part(0, "a", "bash", "{}"))
        llm.ChatBackend._add(calls, part(0, arguments='{"command":'))
        llm.ChatBackend._add(calls, part(0, arguments='"ls"}'))
        self.assertEqual([c["arguments"] for c in calls], ['{"command":"ls"}'])

    def test_dict_and_namespace_provider_fields_are_safe(self):
        ns = SimpleNamespace(
            index=0,
            id="call_signed",
            function=SimpleNamespace(
                name="bash",
                arguments='{"command":"ls"}',
                model_extra={"provider_name": "kept"},
            ),
            model_extra={"thought_signature": "abc"},
        )
        calls = []
        llm.ChatBackend._add(calls, ns)
        self.assertEqual(calls[0]["extra"]["thought_signature"], "abc")
        self.assertEqual(calls[0]["function_extra"]["provider_name"], "kept")

        calls = []
        llm.ChatBackend._add(calls, part(
            0,
            "call_dict",
            "read_file",
            '{"path":"a"}',
            model_extra={"thought_signature": "def"},
        ))
        self.assertEqual(calls[0]["extra"]["thought_signature"], "def")


class ClassificationAndAdaptation(unittest.TestCase):
    def test_model_context_window_exceeded_code_is_context(self):
        exc = llm.classify(
            400,
            "invalid request",
            "model_context_window_exceeded",
        )
        self.assertEqual(exc.kind, "context")

    def test_context_message_is_still_context(self):
        exc = llm.classify(400, "The prompt exceeds the maximum context window")
        self.assertEqual(exc.kind, "context")

    def test_chat_backend_adapts_unsupported_completion_limit(self):
        chat = llm.ChatBackend.__new__(llm.ChatBackend)
        chat.limit_name = "max_completion_tokens"
        chat.max_output = 64000
        chat.effort = None
        chat.messages = []
        self.assertTrue(chat.adapt(
            "unsupported parameter: max_completion_tokens is not allowed"
        ))
        self.assertEqual(chat.limit_name, "max_tokens")

    def test_chat_backend_adapts_effort_without_a_400_loop(self):
        chat = llm.ChatBackend.__new__(llm.ChatBackend)
        chat.limit_name = "max_completion_tokens"
        chat.max_output = 64000
        chat.effort = "high"
        chat.messages = []
        self.assertTrue(chat.adapt("reasoning_effort is unsupported"))
        self.assertIsNone(chat.effort)

    def test_chat_closing_call_keeps_the_cached_tools(self):
        class Stream:
            def __aiter__(self):
                async def chunks():
                    yield SimpleNamespace(
                        usage=None,
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="done", tool_calls=[]),
                                finish_reason="stop",
                            )
                        ],
                    )

                return chunks()

        class Completions:
            def __init__(self):
                self.options = None

            async def create(self, **options):
                self.options = options
                return Stream()

        async def run():
            completions = Completions()
            chat = llm.ChatBackend.__new__(llm.ChatBackend)
            chat.system = "system"
            chat.messages = []
            chat.tools = [llm.Tool("bash", "Run a command", {})]
            chat.effort = None
            chat.max_output = 1024
            chat.limit_name = "max_tokens"
            chat.client = SimpleNamespace(
                chat=SimpleNamespace(completions=completions)
            )
            chat.partial = ""
            before = list(chat.messages)
            await chat._call(allow_tools=True)
            turn = completions.options
            chat.messages = before
            await chat._call(allow_tools=False)
            closing = completions.options
            self.assertEqual(turn.pop("tool_choice"), "auto")
            self.assertEqual(closing.pop("tool_choice"), "none")
            self.assertTrue(turn["tools"])
            self.assertEqual(closing, turn)

        asyncio.run(run())

    def test_anthropic_closing_call_keeps_the_cached_tools(self):
        class Stream:
            async def __aenter__(self):
                async def text():
                    yield "done"

                self.text_stream = text()
                return self

            async def __aexit__(self, *exc):
                return False

            async def get_final_message(self):
                return SimpleNamespace(
                    stop_reason="end_turn",
                    content=[SimpleNamespace(type="text", text="done")],
                    usage=SimpleNamespace(
                        input_tokens=0,
                        output_tokens=1,
                        cache_read_input_tokens=0,
                        cache_creation_input_tokens=0,
                    ),
                )

        class Messages:
            def __init__(self):
                self.options = None

            def stream(self, **options):
                self.options = options
                return Stream()

        async def run():
            messages = Messages()
            chat = llm.AnthropicBackend.__new__(llm.AnthropicBackend)
            chat.system = "system"
            chat.messages = [{"role": "user", "content": [{"type": "text", "text": "go"}]}]
            chat.tools = [llm.Tool("bash", "Run a command", {})]
            chat.effort = None
            chat.max_output = 1024
            chat.client = SimpleNamespace(messages=messages)
            chat.partial = ""
            before = list(chat.messages)
            await chat._call(allow_tools=True)
            turn = messages.options
            chat.messages = before
            await chat._call(allow_tools=False)
            closing = messages.options
            self.assertEqual(turn.pop("tool_choice"), {"type": "auto"})
            self.assertEqual(closing.pop("tool_choice"), {"type": "none"})
            self.assertTrue(turn["tools"])
            self.assertEqual(closing, turn)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
