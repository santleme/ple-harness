import asyncio
import contextlib
import io
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import taskbridge  # noqa: E402


class FakeWS:
    def __init__(self, incoming=None):
        self.incoming = list(incoming or [])
        self.sent = []

    async def recv(self):
        return self.incoming.pop(0)

    def __aiter__(self):
        async def frames():
            for frame in self.incoming:
                yield frame
            self.incoming.clear()
        return frames()

    async def send(self, frame):
        self.sent.append(frame)


class TaskBridge(unittest.TestCase):
    def test_mcp_allows_exact_server_subpath_and_query(self):
        servers = [{"url": "http://127.0.0.1:8000/mcp/apps"}]
        self.assertTrue(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps", servers
        ))
        self.assertTrue(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps?session=1", servers
        ))
        self.assertTrue(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps/tools/list", servers
        ))
        self.assertFalse(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps/../other", servers
        ))
        self.assertFalse(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps/%252e%252e/other", servers
        ))
        self.assertFalse(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps%2fother", servers
        ))
        self.assertFalse(taskbridge.mcp_allows(
            "http://127.0.0.1:8000/mcp/apps/tools;params", servers
        ))
        self.assertFalse(taskbridge.mcp_allows(None, servers))

    def test_mcp_messages_parse_json_and_multiline_sse(self):
        raw = '{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'
        self.assertEqual(taskbridge.MCPClient.messages(raw), [json.loads(raw)])

        sse = (
            "event: message\r\n"
            "data: {\"jsonrpc\":\"2.0\",\"id\":1,\r\n"
            "data: \"result\":{\"ok\":true}}\r\n\r\n"
            "event: message\r\n"
            "data: {\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"ok\":true}}\r\n\r\n"
        )
        parsed = taskbridge.MCPClient.messages(sse)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["id"], 1)

    def test_mcp_rejects_duplicate_answers_and_http_error_notification(self):
        async def run():
            class HTTP:
                def __init__(self):
                    self.calls = []

                async def http(self, url, method, headers, body, timeout_sec):
                    self.calls.append((url, method, headers, body))
                    return {
                        "status": 200,
                        "headers": {"Mcp-Session-Id": "session-1"},
                        "body": (
                                b'data: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'
                                b'data: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'
                        ),
                        "truncated": False,
                    }

            http = HTTP()
            client = taskbridge.MCPClient(
                http, "http://127.0.0.1:8000/mcp", timeout_sec=30
            )
            with self.assertRaisesRegex(taskbridge.MCPError, "duplicate"):
                await client.rpc("tools/list")
            self.assertEqual(client.headers["Mcp-Session-Id"], "session-1")

            async def bad_http(*args, **kwargs):
                return {
                    "status": 400,
                    "headers": {},
                    "body": b'{"error":"bad"}',
                    "truncated": False,
                }

            http.http = bad_http
            with self.assertRaisesRegex(taskbridge.MCPError, "HTTP 400"):
                await client.rpc("notifications/initialized", notify=True)

        asyncio.run(run())

    def test_pending_request_times_out_at_session_deadline(self):
        async def run():
            class OpenWS(FakeWS):
                def __aiter__(self):
                    async def frames():
                        await asyncio.Future()
                        yield ""
                    return frames()

            ws = OpenWS()
            session = taskbridge.Session(
                ws,
                {
                    "instruction": "test",
                    "limits": {"agent_timeout_sec": 0.02},
                    "mcp_servers": [],
                },
            )
            reader = asyncio.create_task(session._read())
            try:
                with self.assertRaises(taskbridge.Cancelled):
                    await session.request("read_file", path="/app/a")
            finally:
                reader.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await reader

        asyncio.run(run())

    def test_cancel_frame_racing_handler_error_sends_done(self):
        async def run():
            task = {
                "instruction": "test",
                "limits": {"agent_timeout_sec": 3600},
                "mcp_servers": [],
            }
            ws = FakeWS([
                json.dumps({"type": "task", **task}),
                json.dumps({"type": "cancel"}),
            ])

            async def handler(session):
                await session.cancelled.wait()
                raise RuntimeError("handler failed")

            await taskbridge._session(ws, handler)
            sent = [json.loads(frame) for frame in ws.sent]
            dones = [message for message in sent if message["type"] == "done"]
            self.assertEqual(len(dones), 1)
            self.assertFalse(any(message["type"] == "error" for message in sent))

        asyncio.run(run())

    def test_malformed_frame_content_is_not_logged(self):
        async def run():
            secret = "hidden task-derived frame content"
            session = taskbridge.Session(
                FakeWS([secret]),
                {"instruction": "test", "limits": {}, "mcp_servers": []},
            )
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                await session._read()
            self.assertNotIn(secret, stderr.getvalue())

        asyncio.run(run())

    def test_uncaught_error_content_is_not_logged_or_sent(self):
        async def run():
            class OpenWS(FakeWS):
                def __aiter__(self):
                    async def frames():
                        await asyncio.Future()
                        yield ""
                    return frames()

            secret = "hidden task-derived exception content"
            ws = OpenWS([
                json.dumps({
                    "type": "task",
                    "instruction": "test",
                    "limits": {},
                    "mcp_servers": [],
                }),
            ])

            async def handler(session):
                raise RuntimeError(secret)

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                await taskbridge._session(ws, handler)
            self.assertNotIn(secret, stderr.getvalue())
            self.assertNotIn(secret, "\n".join(ws.sent))
            self.assertEqual(
                json.loads(ws.sent[-1]),
                {"type": "error", "message": "RuntimeError"},
            )

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
