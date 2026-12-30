"""Checks delivered files against requirements the agent took from the task.

It knows nothing about any task or grader. The agent names its deliverables, a
command that reads values back out of them, and the limits the task states,
each with its wording and source. This module opens the files, compares the
values and reports the margins. It sets no margin of its own: whether one is
wide enough depends on how exact the agent's calculation is, so the agent
decides.
"""

from __future__ import annotations

import csv
import io
import json
import math
import posixpath
import re
import zipfile
from typing import Any

MAX_UNPACKED_BYTES = 200_000_000
CELL_ERRORS = re.compile(rb'<c [^>]*t="e"[^>]*>.*?<v>([^<]*)</v>', re.S)
OPS = {
    "<=": lambda value, limit: value <= limit,
    ">=": lambda value, limit: value >= limit,
    "<": lambda value, limit: value < limit,
    ">": lambda value, limit: value > limit,
    "==": lambda value, limit: math.isclose(value, limit, rel_tol=1e-9, abs_tol=1e-12),
}


def inspect(name: str, data: bytes, depth: int = 0) -> list[str]:
    """Returns what is wrong with one file as a file: empty, broken, cell errors."""
    if not data:
        return [f"{name} is empty"]
    suffix = posixpath.splitext(name)[1].lower()
    try:
        if suffix == ".json":
            json.loads(data)
        elif suffix == ".csv":
            if not any(csv.reader(io.StringIO(data.decode("utf-8-sig")))):
                return [f"{name} has no rows"]
        elif suffix == ".pdf" and not data.startswith(b"%PDF-"):
            return [f"{name} is not a PDF"]
        elif suffix in (".zip", ".xlsx", ".xlsm", ".docx", ".pptx"):
            return _archive(name, data, suffix, depth)
    except (ValueError, csv.Error, zipfile.BadZipFile, RuntimeError, EOFError) as exc:
        return [f"{name} does not open: {exc}"]
    return []


def _archive(name: str, data: bytes, suffix: str, depth: int) -> list[str]:
    problems: list[str] = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = [i for i in archive.infolist() if not i.is_dir()]
        if sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES:
            return []  # too large to open here; the agent's own checks remain
        broken = archive.testzip()
        if broken:
            return [f"{name}: {broken} is damaged"]
        if suffix == ".zip":
            if not infos:
                return [f"{name} holds no files"]
            for info in infos if depth == 0 else []:
                member = archive.read(info)
                problems += inspect(f"{name}/{info.filename}", member, depth + 1)
        elif suffix in (".xlsx", ".xlsm"):
            for info in infos:
                if info.filename.startswith("xl/worksheets/"):
                    found = CELL_ERRORS.findall(archive.read(info))
                    if found:
                        kinds = ", ".join(sorted({f.decode("utf-8", "replace") for f in found}))
                        sheet = posixpath.basename(info.filename)
                        problems.append(f"{name}: {len(found)} error cell(s) in {sheet} ({kinds})")
    return problems


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text).strip().lower()


def parse_values(output: str) -> dict[str, Any]:
    """Reads the JSON object that the agent's command printed last."""
    for line in reversed(output.strip().splitlines()):
        try:
            values = json.loads(line)
        except ValueError:
            continue
        if isinstance(values, dict):
            return values
    raise ValueError("the command did not print a JSON object on one line")


def compare(
    checks: list[dict[str, Any]], values: dict[str, Any], task: str
) -> tuple[list[str], list[tuple[float, str]]]:
    """Returns (problems, [(relative margin, line)]) for the stated limits."""
    problems, margins = [], []
    known = _plain(task)
    for check in checks:
        name, op = str(check.get("name")), str(check.get("op"))
        wording = str(check.get("requirement") or "")
        source = str(check.get("source") or "")
        if not source and (not _plain(wording) or _plain(wording) not in known):
            problems.append(
                f"{name}: its requirement is not the task's wording and names no source"
            )
        try:
            value, limit = float(values[name]), float(check["limit"])
            passed = OPS[op](value, limit)
        except KeyError as exc:
            problems.append(f"{name}: no value, limit or known operator ({exc})")
            continue
        except (TypeError, ValueError) as exc:
            problems.append(f"{name}: not a number ({exc})")
            continue
        if not math.isfinite(value):
            problems.append(f"{name}: {value} is not a finite number")
            continue
        line = f"{name}: {value:g} {op} {limit:g}"
        if not passed:
            problems.append(f"{line} is false")
        elif op != "==":
            # Against 0 there is no relative margin, so it is listed first, unhidden.
            margins.append((abs(limit - value) / abs(limit) if limit else -1.0, line))
    return problems, sorted(margins)


def render(problems: list[str], margins: list[tuple[float, str]], files: int) -> str:
    """The report the agent reads."""
    lines = [f"{files} file(s) opened, {len(margins)} limit(s) met with these margins:"]
    unknown = [text for share, text in margins if share < 0]
    known = [m for m in margins if m[0] >= 0]
    lines += [f"- {text} (margin {100 * share:.3g}%)" for share, text in known[:12]]
    if len(known) > 12:
        lines.append(f"- {len(known) - 12} more, all wider")
    if unknown:
        lines.append("Compared with 0, so the margin is unknown; give value and limit:")
        lines += [f"- {text}" for text in unknown[:40]]
    if not margins:
        lines = [f"{files} file(s) opened."]
    if problems:
        lines += ["Problems:"] + [f"- {p}" for p in problems[:40]]
    else:
        lines.append("No problems found.")
    if margins:
        lines.append("Is each margin wider than the error of your own calculation?")
    return "\n".join(lines)
