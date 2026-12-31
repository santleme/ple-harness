"""Tells from the disk whether the deliverables are there and open.

It knows nothing about any task or grader: only the file names the task's own
text mentions, and which files are newer than the start of the run.
"""

from __future__ import annotations

import csv
import io
import json
import posixpath
import re
import shlex
import zipfile

SUFFIXES = (
    "zip docx xlsx xlsm pptx pdf csv json md txt html xml yaml yml py ifc dxf step"
    " stl png svg"
).split()
# not `<P>.dxf`, `{P}.dxf` or `*.dxf`, which stand for several files
NAMED = re.compile(
    r"(?<![\w}>*])[\w./-]*[\w-]\.(?:" + "|".join(SUFFIXES) + r")\b", re.I
)
SKIPPED = "/proc /sys /dev /tmp /var /run /usr /etc /opt /lib /root/.cache".split()
SPLIT = "=== named ==="
MAX_UNPACKED_BYTES = 200_000_000
CELL_ERRORS = re.compile(rb'<c [^>]*t="e"[^>]*>.*?<v>([^<]*)</v>', re.S)


def named_files(task: str) -> set[str]:
    """The base names of the files a task's text mentions."""
    return {posixpath.basename(m) for m in NAMED.findall(task)}


def find_command(mark: str, names: set[str], workdir: str) -> str:
    """Lists the documents newer than `mark`, then every file with one of `names`."""
    roots = " ".join(dict.fromkeys([shlex.quote(workdir), "/"]))
    skipped = " -o ".join(
        [f"-path {d}" for d in SKIPPED] + ["-name '.?*'", "-name node_modules"]
    )
    files = f"find {roots} \\( {skipped} \\) -prune -o -type f"
    kinds = " -o ".join(f"-iname '*.{s}'" for s in SUFFIXES)
    wanted = " -o ".join(f"-name {shlex.quote(n)}" for n in sorted(names))
    new = f"{files} -newer {mark} \\( {kinds} \\) -print | head -c 40000"
    known = f"{files} \\( {wanted} \\) -print | head -c 40000" if names else "true"
    return f"[ -e {mark} ] && {{ {new}; echo '{SPLIT}'; {known}; }} 2>/dev/null"


def parse_found(output: str) -> tuple[set[str], set[str]]:
    """Returns (new documents, files the task names) from `find_command`'s output."""
    if SPLIT not in output:
        raise ValueError("the file listing is incomplete")
    new, _, known = output.partition(SPLIT)
    return set(new.split("\n")) - {""}, set(known.split("\n")) - {""}


def members(data: bytes) -> set[str]:
    """The base names inside a zip archive; none if it is not one."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return {posixpath.basename(n) for n in archive.namelist()}
    except zipfile.BadZipFile:
        return set()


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
