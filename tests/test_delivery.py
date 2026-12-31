"""Runs `harness.solve` on a scripted model and a real shell.

python -m unittest discover tests   (needs requirements.txt; Linux)
"""

import asyncio
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import harness  # noqa: E402
import llm  # noqa: E402
import taskbridge  # noqa: E402
import telemetry  # noqa: E402


class Session:
    """The evaluator's side, on a local folder."""

    def __init__(self, instruction, workdir, seconds=3600):
        self.instruction, self.workdir = instruction, workdir
        self.limits, self.mcp_servers, self.final_message = {}, [], ""
        self.deadline = time.monotonic() + seconds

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
            return pathlib.Path(path).write_text(data)
        except OSError as exc:
            raise taskbridge.TaskError(str(exc)) from exc

    async def log(self, text):
        pass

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
            if isinstance(step, Exception):
                raise step
            self.messages.append({"role": "assistant", "content": step.text})
            return step

    folder = tempfile.mkdtemp()
    subprocess.run(["bash", "-c", before], cwd=folder, check=True)
    original, llm.conversation = llm.conversation, Model
    try:
        session = Session(instruction, folder, seconds)
        answer = asyncio.run(harness.solve(session, telemetry.Telemetry()))
    except llm.ModelError as exc:
        answer = exc
    finally:
        llm.conversation = original
    return answer, prompts, folder


def say(text):
    return llm.Reply(text=text)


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

    def test_what_the_evaluator_dropped_is_said(self):
        async def cut(session, command, timeout_sec=120):
            result = await original(session, command, timeout_sec)
            return {**result, "truncated": "echo big" in command}

        original = Session.exec
        self.addCleanup(setattr, Session, "exec", original)
        Session.exec = cut
        _, prompts, _ = self.replay(bash("echo big"))
        self.assertIn("incomplete", prompts[1])


if __name__ == "__main__":
    unittest.main()
