"""Runs `harness.solve` on a scripted model and a real shell.

python -m unittest discover tests   (needs requirements.txt; Linux)
"""

import asyncio
import io
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
import time
import types
import unittest
import unittest.mock
import zipfile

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

import harness  # noqa: E402
import llm  # noqa: E402
import taskbridge  # noqa: E402
import telemetry  # noqa: E402
import verify_delivery  # noqa: E402


class Session:
    """The evaluator's side, on a local folder."""

    def __init__(self, instruction, workdir, seconds=3600):
        self.instruction, self.workdir = instruction, workdir
        self.limits, self.mcp_servers, self.final_message = {}, [], ""
        self.deadline = time.monotonic() + seconds
        self.logs = []

    def time_left(self):
        return self.deadline - time.monotonic()

    async def exec(self, command, timeout_sec=120):
        time.sleep(0.02)  # file times are only as fine as the kernel's clock
        done = subprocess.run(
            ["bash", "-c", command], cwd=self.workdir, capture_output=True, text=True
        )
        output = done.stdout + done.stderr
        return {"exit_code": done.returncode, "output": output, "timed_out": False}

    async def read_file(self, path):
        try:
            return pathlib.Path(path).read_bytes()
        except OSError as exc:
            raise taskbridge.TaskError(str(exc)) from exc

    async def write_file(self, path, data, append=False):
        try:
            data = data.encode() if isinstance(data, str) else data
            return pathlib.Path(path).write_bytes(data)
        except OSError as exc:
            raise taskbridge.TaskError(str(exc)) from exc

    async def log(self, text):
        self.logs.append(text)

    async def usage(self, *args):
        pass


def bash(command):
    return llm.Reply(calls=[llm.Call("1", "bash", {"command": command})], stop="tools")


def run(instruction, script, before="", seconds=3600):
    """Plays `script`; returns (final message or error, prompts, folder)."""
    steps, prompts = iter(script), []

    class Model(llm.Backend):
        def results(self, results):
            self.messages.append({"role": "user", "content": str(results)})

        async def call(self, allow_tools=True):
            prompts.append(self.messages[-1]["content"])
            step = next(steps)
            if isinstance(step, tuple):  # (seconds it takes, step)
                await asyncio.sleep(step[0])
                step = step[1]
            if isinstance(step, Exception):
                raise step
            self.messages.append({"role": "assistant", "content": step.text})
            return step

    folder = tempfile.mkdtemp()
    subprocess.run(["bash", "-c", before], cwd=folder, check=True)
    original, llm.conversation = llm.conversation, Model
    try:
        session = Session(instruction, folder, seconds or 0)
        if seconds is None:
            session.time_left = lambda: None
        answer = asyncio.run(harness.solve(session, telemetry.Telemetry()))
    except llm.ModelError as exc:
        answer = exc
    finally:
        llm.conversation = original
    return answer, prompts, folder


def say(text):
    return llm.Reply(text=text)


class DeliveryInspection(unittest.TestCase):
    def zip_bytes(self, files):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for name, content in files:
                archive.writestr(name, content)
        return data.getvalue()

    def test_named_files_extracts_basenames_and_ignores_templates(self):
        self.assertEqual(
            verify_delivery.named_files(
                "Create designs/model.3MF, ./exports/data.ipynb, "
                "parts/model.obj, parts/model.stl, scene.glb, scene.gltf, sheet.ods, "
                "firmware.ino, and a/package.sh; also *.dxf and <P>.dxf."
            ),
            {
                "model.3MF",
                "data.ipynb",
                "model.obj",
                "model.stl",
                "scene.glb",
                "scene.gltf",
                "sheet.ods",
                "firmware.ino",
                "package.sh",
            },
        )

    def test_inspect_validates_json_csv_pdf_and_zip(self):
        self.assertEqual(verify_delivery.inspect("data.json", b'{"ok": true}'), [])
        self.assertEqual(verify_delivery.inspect("data.csv", b"a,b\n1,2\n"), [])
        self.assertEqual(verify_delivery.inspect("report.pdf", b"%PDF-1.7\n"), [])
        self.assertEqual(
            verify_delivery.inspect(
                "bundle.zip", self.zip_bytes([("report.pdf", b"not a pdf")])
            ),
            ["bundle.zip/report.pdf is not a PDF"],
        )

    def test_inspect_reports_empty_and_corrupt_deliverables(self):
        self.assertEqual(verify_delivery.inspect("empty.json", b""), ["empty.json is empty"])
        self.assertTrue(
            any("does not open" in p for p in verify_delivery.inspect("bad.json", b"{"))
        )
        self.assertEqual(
            verify_delivery.inspect("bad.pdf", b"not pdf"),
            ["bad.pdf is not a PDF"],
        )
        self.assertTrue(
            any("does not open" in p for p in verify_delivery.inspect("bad.zip", b"broken"))
        )

    def test_inspect_reports_empty_and_corrupt_zip_archives(self):
        empty = io.BytesIO()
        with zipfile.ZipFile(empty, "w"):
            pass
        self.assertEqual(
            verify_delivery.inspect("empty.zip", empty.getvalue()),
            ["empty.zip holds no files"],
        )

        damaged = bytearray(self.zip_bytes([("a.txt", b"contents")]))
        damaged[0] ^= 0xFF
        self.assertTrue(
            any(
                "damaged" in p
                for p in verify_delivery.inspect("damaged.zip", bytes(damaged))
            )
        )

    def test_zip_members_and_inspection_reject_traversal_and_symlinks(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("../outside.csv", "x\n1\n")
            link = zipfile.ZipInfo("linked.csv")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(link, "../outside.csv")
            archive.writestr("safe.csv", "x\n1\n")

        self.assertEqual(verify_delivery.members(data.getvalue()), {"safe.csv"})
        problems = verify_delivery.inspect("unsafe.zip", data.getvalue())
        self.assertTrue(any("unsafe archive member" in p for p in problems))
        self.assertFalse(any("outside.csv is empty" in p for p in problems))

    def test_zip_bomb_limits_prevent_unbounded_inspection(self):
        data = self.zip_bytes([("large.txt", "x" * 100)])
        original = verify_delivery.MAX_UNPACKED_BYTES
        verify_delivery.MAX_UNPACKED_BYTES = 10
        self.addCleanup(setattr, verify_delivery, "MAX_UNPACKED_BYTES", original)
        with unittest.mock.patch.object(zipfile.ZipFile, "testzip") as opened:
            self.assertEqual(verify_delivery.inspect("large.zip", data), [])
        opened.assert_not_called()

    def problems_when_unreadable(self, instruction, output):
        logged = []

        class LargeFileSession:
            workdir = "/app"

            async def exec(self, command, timeout_sec=120):
                return {"output": output, "timed_out": False}

            async def read_file(self, path):
                raise taskbridge.TaskError(
                    f"{path} is 12000000 bytes, over the 10 MB a read returns"
                )

            async def log(self, text):
                logged.append(text)

        session = LargeFileSession()
        session.instruction = instruction
        box = harness.Toolbox(session, telemetry.Telemetry())
        return asyncio.run(box.delivery_problems()), logged

    def test_a_file_over_the_read_limit_is_not_a_defect(self):
        problems, logged = self.problems_when_unreadable(
            "Write big.csv.", "/app/big.csv\n=== named ===\n/app/big.csv\n"
        )
        self.assertEqual(problems, [])
        self.assertTrue(logged)
        self.assertNotIn("big.csv", "".join(logged))

    def test_names_that_may_be_in_an_unread_zip_are_not_called_missing(self):
        problems, _ = self.problems_when_unreadable(
            "Write a.csv in a zip.", "/app/out.zip\n=== named ===\n"
        )
        self.assertEqual(problems, [])

    def test_a_missing_name_is_still_reported_next_to_a_large_csv(self):
        problems, _ = self.problems_when_unreadable(
            "Write big.csv and a.csv.", "/app/big.csv\n=== named ===\n/app/big.csv\n"
        )
        self.assertEqual(problems, ["Named in the task, but not on disk: a.csv"])


class Delivery(unittest.TestCase):
    def test_a_finished_run_costs_no_extra_call(self):
        answer, prompts, _ = run(
            "Read input.csv and write output/report.csv.",
            [bash("mkdir output; echo 1 > output/report.csv"), say("Delivered.")],
            before="echo 1 > input.csv",
        )
        self.assertEqual((answer, len(prompts)), ("Delivered.", 2))

    def test_stopping_mid_work_does_not_end_the_task(self):
        answer, prompts, folder = run(
            "Save it as Test_Package.docx.",
            [
                bash("mkdir notes; echo x > notes/scratch.txt"),
                say("Now the case tracking. Let me check access."),
                bash("python3 -c \"import zipfile as z; "
                     "z.ZipFile('Test_Package.docx','w').writestr('a','b')\""),
                say("Delivered."),
            ],
        )
        self.assertEqual(answer, "Delivered.")
        self.assertIn("Test_Package.docx", prompts[2])
        self.assertTrue(os.path.exists(f"{folder}/Test_Package.docx"))

    def test_unnamed_deliverable_that_was_never_written(self):
        answer, prompts, _ = run(
            "Draft a memo as a Word document.",
            [say("I will start."), bash("echo x > memo.md"), say("Delivered.")],
        )
        self.assertEqual((answer, len(prompts)), ("Delivered.", 3))

    def test_a_refused_request_restarts_the_conversation(self):
        answer, prompts, _ = run(
            "Write a.csv.",
            [
                bash("echo half > part.txt"),
                llm.ModelError("request", "messages.1: something is off"),
                bash("echo 1 > a.csv"),
                say("Delivered."),
            ],
        )
        self.assertEqual(answer, "Delivered.")
        self.assertIn("Write a.csv.", prompts[2])  # the task's text survives

    def test_a_model_that_refuses_everything_still_ends_in_an_error(self):
        refused = [llm.ModelError("request", "no")] * 9
        answer, prompts, _ = run("Write a.csv.", refused)
        self.assertIsInstance(answer, llm.ModelError)
        self.assertEqual(len(prompts), 1)

    def test_a_placeholder_name_is_asked_about_once(self):
        answer, prompts, _ = run(
            "Write CALC_P.csv for each plant P.",
            [bash("echo 1 > CALC_CUP.csv"), say("Delivered."), say("Complete.")],
        )
        self.assertEqual((answer, len(prompts)), ("Complete.", 3))

    def test_files_inside_the_delivered_zip_count(self):
        pack = "echo 1 > a.csv; python3 -m zipfile -c submission.zip a.csv; rm a.csv"
        answer, prompts, _ = run(
            "Write submission.zip holding a.csv.", [bash(pack), say("Delivered.")]
        )
        self.assertEqual((answer, len(prompts)), ("Delivered.", 2))

    def test_a_broken_deliverable_is_handed_back(self):
        _, prompts, _ = run(
            "Write submission.zip.",
            [
                bash("echo broken > submission.zip"),
                say("Delivered."),
                bash("echo 1 > a.csv; python3 -m zipfile -c submission.zip a.csv"),
                say("Fixed."),
            ],
        )
        self.assertIn("does not open", prompts[2])
        self.assertEqual(len(prompts), 4)


class ToolBatches(unittest.TestCase):
    """Calls of one reply may depend on each other, so they run in order."""

    def act(self, calls, before=""):
        class RemoteSession(Session):
            """Every request takes a round trip, as with the evaluator."""

            async def exec(self, command, timeout_sec=120):
                await asyncio.sleep(0.001)
                return await super().exec(command, timeout_sec)

            async def read_file(self, path):
                await asyncio.sleep(0.01)
                return await super().read_file(path)

            async def write_file(self, path, data, append=False):
                await asyncio.sleep(0.02)
                return await super().write_file(path, data, append)

        class Chat:
            def user(self, text):
                pass

            def results(self, results):
                self.seen = [text for _, text in results]

        folder = tempfile.mkdtemp()
        subprocess.run(["bash", "-c", before], cwd=folder, check=True)
        session, meter = RemoteSession("", folder), telemetry.Telemetry()
        tools = harness.READ_TOOLS + [harness.VISION_TOOL] + harness.WRITE_TOOLS
        with (
            unittest.mock.patch.object(llm, "conversation", lambda *_: Chat()),
            unittest.mock.patch.object(harness, "VISION", True),
        ):
            agent = harness.Agent(
                session, harness.Toolbox(session, meter), "", tools, "", True, meter
            )
            asyncio.run(agent.act(llm.Reply(calls=calls, stop="tools"), floor=0))
        return agent.chat.seen, folder

    def test_every_edit_of_one_file_is_kept(self):
        calls = [
            llm.Call(str(i), "edit_file", {"path": "a", "old_text": old, "new_text": str(i)})
            for i, old in enumerate("ABCD")
        ]
        _, folder = self.act(calls, before="printf 'A B C D' > a")
        self.assertEqual(pathlib.Path(folder, "a").read_text(), "0 1 2 3")

    def test_a_file_written_first_can_be_run_next(self):
        seen, _ = self.act([
            llm.Call("1", "write_file", {"path": "a.sh", "content": "echo made"}),
            llm.Call("2", "bash", {"command": "bash a.sh"}),
        ])
        self.assertTrue(seen[1].startswith("exit code 0\nmade"), seen[1])

    def test_each_image_stays_with_its_call(self):
        calls = [
            llm.Call("1", "view_image", {"path": "a.png"}),
            llm.Call("2", "bash", {"command": "true"}),
            llm.Call("3", "view_image", {"path": "b.gif"}),
        ]
        self.act(calls, before="printf '\\x89PNG' > a.png; printf 'GIF8' > b.gif")
        self.assertEqual(
            [[i.mime for i in c.images] for c in calls],
            [["image/png"], [], ["image/gif"]],
        )


class Logs(unittest.TestCase):
    """The rules forbid logging task content, and failures must stay traceable."""

    SECRET = "text taken from the task"

    def played(self, *steps):
        logs = []

        async def log(session, text):
            logs.append(text)

        with (
            unittest.mock.patch.object(Session, "log", log),
            unittest.mock.patch.multiple(harness, VERIFY_ROUNDS=1, FINAL_CHECK=False),
        ):
            answer, _, _ = run("Write a.csv.", [bash("echo 1 > a.csv"), *steps])
        return answer, "\n".join(logs)

    def test_tool_calls_leave_their_name_only(self):
        box = harness.Toolbox(Session("", tempfile.mkdtemp()), telemetry.Telemetry())
        box.mcp["cad__export"] = (None, {"name": "export"})
        for name, args in (
            ("write_file", {"path": "a", "content": self.SECRET}),
            ("write_file", {self.SECRET: 1}),
            ("mcp_call", {"tool": "cad__export", "arguments": {"x": self.SECRET}}),
            ("mcp_call", {"tool": self.SECRET, "arguments": {}}),
            (self.SECRET, {}),
        ):
            call = llm.Call("1", name, args)
            asyncio.run(box.run(call, {"write_file", "mcp_call"}, 60))
        logs = "\n".join(box.session.logs)
        self.assertNotIn(self.SECRET, logs)
        self.assertIn("write_file", logs)
        self.assertIn("cad__export", logs)

    def test_a_review_is_not_copied(self):
        answer, logs = self.played(say("Done."), say(f"1. {self.SECRET}"), say("Fixed."))
        self.assertEqual(answer, "Fixed.")
        self.assertIn("review", logs)
        self.assertNotIn(self.SECRET, logs)

    def test_a_refused_request_says_why_without_quoting_it(self):
        refused = llm.classify(
            400, f"tool_choice: not supported near '{self.SECRET}'", "invalid_request_error"
        )
        _, logs = self.played(refused, say("Done."), say("PASS"))
        for part in ("400", "invalid_request_error", "tool_choice"):
            self.assertIn(part, logs)
        self.assertNotIn(self.SECRET, logs)


class StopOnDelivery(unittest.TestCase):
    """The work ends when every file the task names is in place."""

    def setUp(self):
        for name, value in (
            ("STOP_ON_DELIVERY", True), ("FINAL_CHECK", False), ("VERIFY_ROUNDS", 0),
        ):
            self.addCleanup(setattr, harness, name, getattr(harness, name))
            setattr(harness, name, value)

    def test_the_first_complete_delivery_ends_the_work(self):
        answer, prompts, _ = run(
            "Write a.csv and b.json.",
            [bash("echo 1 > a.csv"), bash("echo {} > b.json"), say("Summary.")],
        )
        self.assertEqual((answer, len(prompts)), ("Summary.", 3))
        self.assertNotIn("Stop working now", prompts[1])
        self.assertIn("Stop working now", prompts[2])

    def test_a_file_that_does_not_open_does_not_end_it(self):
        _, prompts, _ = run(
            "Write b.json.",
            [bash("echo { > b.json"), bash("echo {} > b.json"), say("Summary.")],
        )
        self.assertNotIn("Stop working now", prompts[1])
        self.assertIn("Stop working now", prompts[2])

    def test_editing_a_given_file_does_not_end_it(self):
        _, prompts, _ = run(
            "Correct a.csv.",
            [bash("echo 2 > a.csv"), bash("echo 3 >> a.csv"), say("Done.")],
            before="echo 1 > a.csv; touch -d '1 hour ago' a.csv",
        )
        self.assertFalse(any("Stop working now" in str(p) for p in prompts))

    def test_a_task_that_names_no_file_runs_to_the_end(self):
        _, prompts, _ = run(
            "Write a memo.", [bash("echo 1 > memo.md"), bash("true"), say("Done.")]
        )
        self.assertFalse(any("Stop working now" in str(p) for p in prompts))

    def test_a_document_for_a_reader_is_not_a_package(self):
        for names, package in (
            ({"o.zip", "design_basis.md"}, True),
            ({"plan.dxf", "calculations.pdf"}, True),
            ({"memo.docx", "calc.xlsx"}, False),
            ({"Slides.PPTX"}, False),
            ({"memo.md"}, False),
        ):
            self.assertEqual(verify_delivery.is_package(names), package, names)

    def test_a_written_document_does_not_end_it(self):
        _, prompts, _ = run(
            "Write memo.md from load.csv.",
            [bash("echo 1 > memo.md"), bash("true"), say("Done.")],
            before="echo 1 > load.csv",
        )
        self.assertFalse(any("Stop working now" in str(p) for p in prompts))

    def test_the_final_check_still_follows_and_may_use_tools(self):
        harness.FINAL_CHECK = True
        answer, prompts, _ = run(
            "Write a.csv.",
            [bash("echo 1 > a.csv"), say("First."), bash("echo 2 > a.csv"),
             bash("echo 3 > a.csv"), say("Second.")],
        )
        self.assertEqual((answer, len(prompts)), ("Second.", 5))
        self.assertIn("Stop working now", prompts[1])
        self.assertIn("Before this is final", prompts[2])

    def test_off_the_work_goes_on(self):
        harness.STOP_ON_DELIVERY = False
        _, prompts, _ = run("Write a.csv.", [bash("echo 1 > a.csv"), say("Done.")])
        self.assertNotIn("Stop working now", str(prompts))


class PackedRows(unittest.TestCase):
    """Rows of a requirements table that state several values are found."""

    TABLE = (
        "document,clause,value\n"
        "A,1.2,max 2 sizes; 3 types; 9 m\n"
        "A,1.3,\"1,350 kN\"\n"
        "A,1.4,M12 bolts; grade 8; as noted\n"
    )

    def test_only_a_row_with_several_values(self):
        rows = verify_delivery.packed_rows("r.csv", self.TABLE.encode())
        self.assertEqual(rows, [(3, "1.2: max 2 sizes; 3 types; 9 m")])

    def test_other_tables_are_left_alone(self):
        table = self.TABLE.replace("clause", "tag").encode()
        self.assertEqual(verify_delivery.packed_rows("r.csv", table), [])

    def test_a_calculation_table_is_left_alone(self):
        table = self.TABLE.replace("document", "parameter").encode()
        self.assertEqual(verify_delivery.packed_rows("r.csv", table), [])

    def final_prompt(self, task, make):
        self.addCleanup(setattr, harness, "FINAL_CHECK", harness.FINAL_CHECK)
        harness.FINAL_CHECK = True
        _, prompts, _ = run(task, [bash(make), say("One."), say("Two.")])
        return str(prompts[2])

    def test_other_files_do_not_crowd_out_the_table(self):
        prompt = self.final_prompt(
            "Write r.csv.",
            "mkdir a; for i in $(seq 30); do echo '{}' > a/$i.json; echo 1 > a/$i.csv; "
            f"done; cat > r.csv <<'EOF'\n{self.TABLE}EOF",
        )
        self.assertIn("max 2 sizes; 3 types; 9 m", prompt)

    def test_a_table_that_cannot_be_read_does_not_hide_the_next(self):
        read = Session.read_file

        async def refuse(session, path):
            if path.endswith("a.csv"):
                raise taskbridge.TaskError("too large")
            return await read(session, path)

        self.addCleanup(setattr, Session, "read_file", read)
        Session.read_file = refuse
        prompt = self.final_prompt(
            "Write a.csv and r.csv.",
            f"echo 1 > a.csv; cat > r.csv <<'EOF'\n{self.TABLE}EOF",
        )
        self.assertIn("max 2 sizes; 3 types; 9 m", prompt)

    def test_the_fullest_rows_of_all_tables_come_first(self):
        many = "clause,value\n" + "".join(f"{i},1; 2; 3\n" for i in range(25))
        prompt = self.final_prompt(
            "Write a.csv and b.csv.",
            f"cat > a.csv <<'EOF'\n{many}EOF\n"
            "printf 'clause,value\\n10.2,1; 2; 3; 4; 5\\n' > b.csv",
        )
        self.assertIn("- 10.2: 1; 2; 3; 4; 5", prompt)

    def test_in_a_workbook_with_a_gap_inside_a_zip(self):
        space = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        sheet = (
            f"<worksheet {space}><sheetData>"
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>'
            '<row r="2"><c r="A2"><v>7</v></c><c r="C2" t="inlineStr"><is>'
            "<t>2 m; 3 m; 4 m</t></is></c></row></sheetData></worksheet>"
        )
        shared = f"<sst {space}><si><t>Clause</t></si><si><t>Value</t></si></sst>"
        book, outer = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(book, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", sheet)
            z.writestr("xl/sharedStrings.xml", shared)
        with zipfile.ZipFile(outer, "w") as z:
            z.writestr("p/r.xlsx", book.getvalue())
        rows = verify_delivery.packed_rows("o.zip", outer.getvalue())
        self.assertEqual(rows, [(3, "7: 2 m; 3 m; 4 m")])

    def test_a_broken_file_gives_none(self):
        for name in ("r.xlsx", "r.zip", "r.csv"):
            self.assertEqual(verify_delivery.packed_rows(name, b"\xff\x00"), [])

    def test_the_final_check_names_the_rows(self):
        self.addCleanup(setattr, harness, "FINAL_CHECK", harness.FINAL_CHECK)
        harness.FINAL_CHECK = True
        make = f"cat > r.csv <<'EOF'\n{self.TABLE}EOF"
        _, prompts, _ = run("Write r.csv.", [bash(make), say("One."), say("Two.")])
        self.assertIn("max 2 sizes; 3 types; 9 m", prompts[2])


class FinalCheck(unittest.TestCase):
    """The worker reads its files once more against the task."""

    TASK = "Write a.csv."

    def setUp(self):
        self.addCleanup(setattr, harness, "FINAL_CHECK", harness.FINAL_CHECK)
        harness.FINAL_CHECK = True

    def test_happens_once_and_its_answer_is_the_final_message(self):
        answer, prompts, _ = run(
            self.TASK, [bash("echo 1 > a.csv"), say("First."), say("Second.")]
        )
        self.assertEqual((answer, len(prompts)), ("Second.", 3))
        self.assertIn(self.TASK, prompts[2])

    def test_a_model_failure_keeps_the_earlier_answer(self):
        failure = llm.ModelError("fatal", "gone")
        answer, _, _ = run(self.TASK, [bash("echo 1 > a.csv"), say("First."), failure])
        self.assertEqual(answer, "First.")

    def test_a_file_it_breaks_is_handed_back(self):
        make = "echo 1 > a.csv; python3 -m zipfile -c out.zip a.csv"
        answer, prompts, _ = run(
            "Write out.zip.",
            [
                bash(make),
                say("First."),
                bash("echo broken > out.zip"),
                say("Second."),
                bash(make),
                say("Third."),
            ],
        )
        self.assertIn("does not open", prompts[4])
        self.assertEqual(answer, "Third.")

    def test_is_skipped_without_time_for_it(self):
        script = [bash("echo 1 > a.csv"), say("First.")]
        answer, prompts, _ = run(self.TASK, script, seconds=120)
        self.assertEqual((answer, len(prompts)), ("First.", 2))


class Budget(unittest.TestCase):
    """Work ends on its own budget, and the final check has time of its own."""

    def setUp(self):
        for name, value in (("FINAL_CHECK", True), ("WORK_SEC", 1)):
            self.addCleanup(setattr, harness, name, getattr(harness, name))
            setattr(harness, name, value)

    def test_endless_improving_is_stopped_and_still_checked(self):
        better = bash("echo 1 > a.csv; sleep 0.6")
        answer, prompts, _ = run(
            "Write a.csv.",
            [better, better, say("Summary."), bash("echo 2 > a.csv"), say("Checked.")],
            seconds=21600,
        )
        self.assertIn("Stop working now", prompts[2])
        self.assertIn("Before this is final", prompts[3])
        self.assertEqual(answer, "Checked.")

    def test_the_model_is_told_the_budget_and_not_the_task_limit(self):
        harness.WORK_SEC = 40 * 60
        _, prompts, _ = run(
            "Write a.csv.",
            [bash("echo 1 > a.csv"), say("Summary."), say("Checked.")],
            seconds=21600,
        )
        self.assertRegex(prompts[1], r"\[(39|40) minutes")

    def test_a_very_short_task_still_gets_work_and_wrap_up_time(self):
        self.shorten(FINAL_CHECK=False, VERIFY_ROUNDS=1)
        wrap_up, kept, settle, floor, work, rounds = harness.time_budget(4)
        self.assertEqual((wrap_up, kept, settle, rounds), (1, 0, 0, 0))
        self.assertGreater(work, 0)
        self.assertLessEqual(floor + work, 4)

        answer, prompts, _ = run(
            "Write a.csv.",
            [bash("echo 1 > a.csv"), say("Delivered.")],
            seconds=4,
        )
        self.assertEqual((answer, len(prompts)), ("Delivered.", 2))

    def test_a_short_checkable_task_keeps_a_usable_work_window(self):
        self.shorten(WORK_SEC=2400, VERIFY_ROUNDS=1)
        wrap_up, kept, settle, floor, work, rounds = harness.time_budget(900)
        self.assertEqual((wrap_up, kept, settle, rounds), (180, 0, 600, 0))
        self.assertGreaterEqual(work, harness.MIN_WORK_SEC)
        self.assertLessEqual(floor + work, 900)

        wrap_up, kept, settle, floor, work, rounds = harness.time_budget(960)
        self.assertEqual((wrap_up, kept, settle, rounds), (180, 120, 600, 1))
        self.assertGreaterEqual(work, harness.MIN_WORK_SEC)
        self.assertLessEqual(floor + work, 960)

    def test_floor_reservations_cannot_make_command_or_model_time_negative(self):
        class Clock:
            def time_left(self):
                return 10

        agent = object.__new__(harness.Agent)
        agent.session = Clock()
        agent.deadline = time.monotonic() + 1
        self.assertEqual(agent.cut(20), 0)
        self.assertEqual(agent.command_time(20), 0)

    def test_delivery_is_not_checked_after_its_usable_window_is_gone(self):
        class Box:
            async def delivery_problems(self):
                raise AssertionError("delivery check should not run")

        class Worker:
            box = Box()

            def left(self):
                return -1

            class Session:
                async def log(self, text):
                    pass

            session = Session()

        self.assertEqual(asyncio.run(harness.settle_delivery(Worker(), 10)), "")

    def test_a_missing_file_is_asked_for_after_the_budget(self):
        _, prompts, folder = run(
            "Write a.csv.",
            [
                bash("sleep 1.1"),
                say("Summary."),
                say("Checked."),
                bash("echo 1 > a.csv"),
                say("Delivered."),
            ],
            seconds=21600,
        )
        self.assertIn("a.csv", prompts[3])
        self.assertTrue(os.path.exists(f"{folder}/a.csv"))

    def command_timeout(self, work_sec):
        """What a command that asks for 600 s is given."""
        harness.WORK_SEC = work_sec
        given, original = [], Session.exec

        async def exec(session, command, timeout_sec=120):
            given.append((command, timeout_sec))
            return await original(session, command, timeout_sec)

        self.addCleanup(setattr, Session, "exec", original)
        Session.exec = exec
        slow = llm.Call("1", "bash", {"command": "echo 1 > a.csv", "timeout_sec": 600})
        run(
            "Write a.csv.",
            [llm.Reply(calls=[slow], stop="tools"), say("Summary."), say("Checked.")],
            seconds=21600,
        )
        return dict(given)["echo 1 > a.csv"]

    def test_a_command_may_not_outlast_the_budget(self):
        self.assertIn(self.command_timeout(300), range(290, 301))

    def test_a_command_at_the_end_still_gets_a_usable_time(self):
        self.assertEqual(self.command_timeout(1), harness.COMMAND_SEC)

    def test_a_reply_being_written_at_the_end_is_kept(self):
        late = (1.3, bash("echo 1 > a.csv"))
        _, prompts, folder = run(
            "Write a.csv.", [late, say("Summary."), say("Checked.")], seconds=21600
        )
        self.assertTrue(os.path.exists(f"{folder}/a.csv"))
        self.assertIn("Stop working now", prompts[1])

    def test_the_summary_has_its_time_even_after_a_long_overrun(self):
        self.shorten(FINAL_CHECK=False, WRAP_UP_SEC=5.5)
        late = (6.7, bash("echo 1 > a.csv"))
        answer, _, _ = run("Write a.csv.", [late, say("Summary.")], seconds=None)
        self.assertEqual(answer, "Summary.")

    def test_the_grace_ends(self):
        self.shorten(GRACE_SEC=0.3, FINAL_CHECK=False)
        started = time.monotonic()
        answer, _, _ = run(
            "Write a.csv.",
            [bash("echo 1 > a.csv"), (30, say("Late.")), say("Summary.")],
            seconds=21600,
        )
        self.assertEqual(answer, "Summary.")
        self.assertLess(time.monotonic() - started, 10)

    def test_the_grace_never_touches_the_time_kept_at_the_end_of_the_task(self):
        self.shorten(FINAL_CHECK=False, WORK_SEC=2400)
        started = time.monotonic()
        _, prompts, _ = run("Write a.csv.", [(30, say("Late."))], seconds=4)
        self.assertEqual(len(prompts), 1)
        self.assertLess(time.monotonic() - started, 4)

    def shorten(self, **values):
        for name, value in values.items():
            self.addCleanup(setattr, harness, name, getattr(harness, name))
            setattr(harness, name, value)

    def test_a_call_that_fails_slowly_is_not_work(self):
        self.shorten(RETRY_WAITS=(0.01,))
        _, prompts, _ = run(
            "Write a.csv.",
            [
                (1.3, llm.ModelError("retry", "timed out")),
                bash("echo 1 > a.csv"),
                say("Summary."),
                say("Checked."),
            ],
            seconds=21600,
        )
        self.assertNotIn("Stop working now", "".join(prompts))

    def test_an_outage_ends_a_task_without_a_time_limit(self):
        self.shorten(RETRY_WAITS=(0.01, 0.01))
        busy = [llm.ModelError("retry", "busy")] * 50
        answer, prompts, _ = run("Write a.csv.", busy, seconds=None)
        self.assertIsInstance(answer, llm.ModelError)
        self.assertEqual(len(prompts), 3)

    def test_a_remark_does_not_replace_the_summary(self):
        self.shorten(WORK_SEC=2400, REVISE_SEC=0.5)
        remark = bash("sleep 0.6")
        remark.text = "Let me check row 12."
        for closing in (llm.ModelError("fatal", "gone"), say("")):
            answer, prompts, _ = run(
                "Write a.csv.",
                [bash("echo 1 > a.csv"), say("Full summary."), remark, closing],
                seconds=21600,
            )
            self.assertEqual((answer, len(prompts)), ("Full summary.", 4))

    def test_the_review_and_its_fixes_have_a_budget(self):
        self.shorten(FINAL_CHECK=False, WORK_SEC=2400, VERIFY_ROUNDS=1)
        for seconds in (21600, None):
            answer, prompts, _ = run(
                "Write a.csv.",
                [
                    bash("echo 1 > a.csv"),
                    say("First."),
                    bash("cat a.csv"),
                    say("1. a.csv is wrong."),
                    bash("echo 2 > a.csv"),
                    say("Fixed."),
                ],
                seconds=seconds,
            )
            self.assertEqual(answer, "Fixed.")
            self.assertRegex(prompts[3], r"\[1[45] minutes")
            self.assertRegex(prompts[5], r"\[1[45] minutes")

    def test_waiting_for_the_provider_is_not_work(self):
        self.addCleanup(setattr, harness, "RETRY_WAITS", harness.RETRY_WAITS)
        harness.RETRY_WAITS = (1.2,)
        _, prompts, _ = run(
            "Write a.csv.",
            [
                llm.ModelError("retry", "busy"),
                bash("echo 1 > a.csv"),
                say("Summary."),
                say("Checked."),
            ],
            seconds=21600,
        )
        self.assertNotIn("Stop working now", "".join(prompts))


class LongResults(unittest.TestCase):
    """A result too long to show can still be read in full."""

    ROWS = "for i in $(seq 9000); do echo row-$i; done"
    LOST = "row-6000\\n"  # in the part that is cut; as it appears in a prompt

    def replay(self, *steps):
        done = [bash("echo 1 > a.csv"), say("Delivered.")]
        return run("Write a.csv.", [*steps, *done], before=f"({self.ROWS}) > rows.txt")

    def follow(self, first):
        """Reads the cut lines the way the result says to."""
        _, prompts, folder = self.replay(first)
        self.assertNotIn(self.LOST, prompts[1])
        hint = re.search(r"sed -n '\d+,\d+p' [^\s\]]+", prompts[1])
        self.assertIsNotNone(hint, "the result does not say how to read the rest")
        done = subprocess.run(
            ["bash", "-c", hint[0]], cwd=folder, capture_output=True, text=True
        )
        self.assertIn("row-6000\n", done.stdout)
        return hint[0]

    def test_a_command(self):
        self.follow(bash(self.ROWS))

    def test_a_file_is_read_from_where_it_is(self):
        read = llm.Call("1", "read_file", {"path": "rows.txt"})
        self.assertIn("/rows.txt", self.follow(llm.Reply(calls=[read], stop="tools")))

    def test_a_short_result_is_left_alone(self):
        _, prompts, _ = self.replay(bash("echo row-1"))
        self.assertNotIn("cut", prompts[1])

    def test_a_copy_that_cannot_be_saved_does_not_stop_the_task(self):
        async def full(*args, **kwargs):
            raise taskbridge.TaskError("disk full")

        self.addCleanup(setattr, Session, "write_file", Session.write_file)
        Session.write_file = full
        answer, prompts, _ = self.replay(bash(self.ROWS))
        self.assertEqual(answer, "Delivered.")
        self.assertIn("characters cut", prompts[1])

    def test_one_long_line_is_read_by_bytes(self):
        # accents, so that bytes and characters are not the same count
        make = "python3 -c \"print('é' * 25000 + 'MID' 'DLE' + 'é' * 25000)\""
        read = llm.Call("1", "read_file", {"path": "line.txt"})
        for step in (bash(make), llm.Reply(calls=[read], stop="tools")):
            _, prompts, folder = run(
                "Write a.csv.",
                [step, bash("echo 1 > a.csv"), say("Delivered.")],
                before=f"{make} > line.txt",
            )
            self.assertNotIn("MIDDLE", prompts[1])
            hint = re.search(r"tail -c \+\d+ \S+ \| head -c \d+", prompts[1])
            self.assertIsNotNone(hint)
            done = subprocess.run(["bash", "-c", hint[0]], cwd=folder, capture_output=True)
            text = done.stdout.decode()  # strict: no character is split
            self.assertIn("MIDDLE", text)
            cut = int(re.search(r"(\d+) characters cut", prompts[1])[1])
            self.assertEqual(len(text), cut)

    def test_half_an_emoji_does_not_lose_the_result(self):
        original = Session.exec

        async def broken(session, command, timeout_sec=120):
            result = await original(session, command, timeout_sec)
            if "echo row-$i" in command:
                result["output"] += "\ud83d"
            return result

        self.addCleanup(setattr, Session, "exec", original)
        Session.exec = broken
        _, prompts, _ = self.replay(bash(self.ROWS))
        self.assertIn("row-9000", prompts[1])
        self.assertIn("sed -n", prompts[1])

    def test_what_the_evaluator_dropped_is_said(self):
        async def cut(session, command, timeout_sec=120):
            result = await original(session, command, timeout_sec)
            return {**result, "truncated": "echo big" in command}

        original = Session.exec
        self.addCleanup(setattr, Session, "exec", original)
        Session.exec = cut
        _, prompts, _ = self.replay(bash("echo big"))
        self.assertIn("incomplete", prompts[1])


class Restart(unittest.TestCase):
    """What the agent was asked to do outlives the conversation it was asked in."""

    FULL = harness.COMPACT_AT_TOKENS + 1

    def setUp(self):
        self.addCleanup(setattr, harness, "FINAL_CHECK", harness.FINAL_CHECK)
        harness.FINAL_CHECK = True

    def full(self, command):
        reply = bash(command)
        reply.input_tokens = self.FULL
        return reply

    def test_the_final_check_survives_notes_that_leave_it_out(self):
        answer, prompts, _ = run(
            "Write a.csv.",
            [
                bash("echo 1 > a.csv"),
                say("First."),
                self.full("cat a.csv"),
                say("a.csv is written."),
                say("Second."),
            ],
        )
        self.assertEqual(answer, "Second.")
        self.assertIn(harness.FINAL.format(task="Write a.csv."), prompts[4])
        self.assertIn("a.csv is written.", prompts[4])

    def test_the_final_check_survives_an_overflow(self):
        overflow = llm.ModelError("context", "too long")
        script = [bash("echo 1 > a.csv"), say("First."), overflow, say("Second.")]
        _, prompts, _ = run("Write a.csv.", script)
        self.assertIn(harness.FINAL.format(task="Write a.csv."), prompts[3])

    def test_a_missing_file_is_still_asked_for_after_a_refusal(self):
        harness.FINAL_CHECK = False
        refused = llm.ModelError("request", "no")
        script = [bash("ls"), say("Done."), refused, bash("echo 1 > a.csv"), say("Ok.")]
        _, prompts, _ = run("Write a.csv.", script)
        self.assertIn("not on disk: a.csv", prompts[3])

    def test_only_the_latest_request_is_repeated(self):
        script = [
            bash("ls"),
            say("First."),
            say("Second."),
            self.full("echo 1 > a.csv"),
            say("Notes."),
            say("Third."),
        ]
        _, prompts, _ = run("Write a.csv.", script)
        self.assertIn("not on disk: a.csv", prompts[5])
        self.assertNotIn("Before this is final", prompts[5])

    def test_the_first_stretch_of_work_has_nothing_to_repeat(self):
        harness.FINAL_CHECK = False
        script = [self.full("echo 1 > a.csv"), say("Notes."), say("Delivered.")]
        _, prompts, _ = run("Write a.csv.", script)
        self.assertTrue(prompts[2].startswith("Write a.csv."))
        self.assertTrue(prompts[2].endswith("Notes."))

    def test_an_overflow_while_writing_notes_does_not_swallow_the_next_reply(self):
        harness.FINAL_CHECK = False
        overflow = llm.ModelError("context", "too long")
        script = [self.full("ls"), overflow, bash("echo 1 > a.csv"), say("Delivered.")]
        answer, _, folder = run("Write a.csv.", script)
        self.assertEqual(answer, "Delivered.")
        self.assertTrue(os.path.exists(f"{folder}/a.csv"))


if __name__ == "__main__":
    unittest.main()
