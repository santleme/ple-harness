"""Runs `harness.solve` on a scripted model and a real shell.

python -m unittest discover tests   (needs requirements.txt; Linux)
"""

import asyncio
import os
import pathlib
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


if __name__ == "__main__":
    unittest.main()
