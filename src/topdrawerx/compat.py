"""Legacy coverage: what would a real ``.top`` file need?

The original's command set is enormous and most of it is never used.  Rather
than working through the manual, point tdx at a directory of old files and
implement what actually appears.  There are two views of it:

``tdx --check *.top``
    reads the files without running them and counts the verbs it does not
    know.  Cheap, and blind to everything past the first word.

``tdx --report *.top``
    *runs* each file leniently and ranks what actually went wrong.  It sees
    what ``--check`` cannot -- a qualifier the verb does not accept, a symbol
    code, data that never arrived -- and it follows ``SET FILE INPUT``, so a
    figure directory is measured as it really is.

The second is the roadmap: the top row is the next thing to implement.
"""

from __future__ import annotations

import os
import pathlib
import re
from collections import Counter
from dataclasses import dataclass, field

from .errors import TdxError
from .lexer import LineKind, scan_line
from .registry import COMMANDS, SETTERS


@dataclass
class Usage:
    name: str
    count: int
    supported: bool


def scan_text(text: str, counter: Counter | None = None) -> Counter:
    """Count command usages in one script."""
    counter = Counter() if counter is None else counter
    for raw in text.splitlines():
        try:
            line = scan_line(raw)
        except TdxError:
            counter["<unlexable line>"] += 1
            continue
        if line.kind is not LineKind.COMMAND or not line.tokens:
            continue
        word = line.tokens[0].text.upper()
        try:
            cmd = COMMANDS.resolve(word)
        except TdxError:
            counter[word] += 1
            continue
        if cmd.name == "SET" and len(line.tokens) > 1:
            prop = line.tokens[1].text.upper()
            try:
                setter = SETTERS.resolve(prop)
            except TdxError:
                counter[f"SET {prop}"] += 1
                continue
            counter[f"SET {setter.name}"] += 1
            continue
        counter[cmd.name] += 1
    return counter


def scan_files(paths: list[str]) -> Counter:
    counter: Counter = Counter()
    for path in paths:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            scan_text(fh.read(), counter)
    return counter


def is_supported(name: str) -> bool:
    try:
        if name.startswith("SET "):
            SETTERS.resolve(name[4:])
        else:
            COMMANDS.resolve(name)
    except TdxError:
        return False
    return True


def usages(counter: Counter) -> list[Usage]:
    return [
        Usage(name=name, count=count, supported=is_supported(name))
        for name, count in counter.most_common()
    ]


def report(paths: list[str]) -> str:
    counter = scan_files(paths)
    rows = usages(counter)
    if not rows:
        return "no commands found"
    width = max(len(r.name) for r in rows)
    total = sum(r.count for r in rows)
    missing = sum(r.count for r in rows if not r.supported)
    lines = [f"{len(paths)} file(s), {total} command(s), {missing} unsupported", ""]
    for row in rows:
        mark = "ok" if row.supported else "TODO"
        lines.append(f"  {mark:<4}  {row.name:<{width}}  {row.count:>5}")
    return "\n".join(lines)


# -- running the files --------------------------------------------------
#
# Counting verbs only tells you which lines tdx will refuse to start.  Running
# tells you which lines it refuses to finish, which is a longer and more
# useful list -- and it is the only way to see through SET FILE INPUT.

#: Quoted names in messages.  Only whitespace-free ones, so the apostrophe in
#: "don't know" is not read as the start of a quote.
_QUOTED = re.compile(r"'[^'\s]*'|\"[^\"\s]*\"")
_NUMBER = re.compile(r"(?<![\w.])[+-]?\d+(?:\.\d*)?(?:[eEdD][+-]?\d+)?(?![\w.])")


#: The "somefile.top line 12: " an include puts in front of its own failures.
_WHERE = re.compile(r"^\S+ line \d+: ")


def reason_class(message: str) -> str:
    """Group messages that differ only in what they name.

    ``unknown title position 'RED'`` and ``... 'GREEN'`` are one job, not two,
    and the ranking is only useful if they land in the same row.  The same goes
    for where it happened: a command tdx lacks is the same gap whether the line
    was in the file you named or in one it included.
    """
    while True:
        stripped = _WHERE.sub("", message)
        if stripped == message:
            break
        message = stripped
    return _NUMBER.sub("N", _QUOTED.sub("<>", message)).strip()


@dataclass
class Trouble:
    """One class of failure, and where it happened."""

    reason: str
    count: int = 0
    files: set[str] = field(default_factory=set)
    #: A few of the actual lines, for reading.
    examples: list[str] = field(default_factory=list)

    def note(self, filename: str, detail: str, keep: int) -> None:
        self.count += 1
        self.files.add(filename)
        if detail not in self.examples and len(self.examples) < keep:
            self.examples.append(detail)


@dataclass
class FileResult:
    path: str
    lines: int = 0
    skipped: int = 0
    frames: int = 0
    items: int = 0
    error: str | None = None

    @property
    def blank(self) -> bool:
        """True if the file produced nothing to look at."""
        return self.error is not None or self.items == 0


def run_file(path: str) -> tuple[FileResult, list[tuple[str, str]]]:
    """Run one file leniently.  Returns its result and its (reason, line) pairs."""
    from .session import Session

    result = FileResult(path=path)
    troubles: list[tuple[str, str]] = []
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        result.error = str(exc)
        return result, troubles
    result.lines = len(text.splitlines())

    session = Session(base_dir=pathlib.Path(path).parent)
    try:
        session.run(text, lenient=True)
    except TdxError as exc:  # a lenient run should not, but let us survive it
        result.error = str(exc)
    result.frames = len([f for f in session.frames if f.items])
    result.items = sum(len(f.items) for f in session.frames)
    result.skipped = len(session.skipped)
    for entry in session.skipped:
        # "line 12: unknown command 'DEFINE'  [define value emax=800.]"
        head, _, source = entry.partition("  [")
        _, _, message = head.partition(": ")
        troubles.append((message, source.rstrip("]").strip() or head))
    for warning in session.warnings:
        _, _, message = warning.partition(": ") if warning.startswith("line ") else ("", "", warning)
        if message.startswith("skipped in "):
            located = message[len("skipped in ") :]
            # The source line itself is inside the included file, so name the
            # place instead: "labels.top line 5: unknown command '<PI0>'".
            troubles.append((located, located))
    return result, troubles


def run_report(paths: list[str], examples: int = 3) -> str:
    """Run every file and rank what went wrong, worst first."""
    results: list[FileResult] = []
    classes: dict[str, Trouble] = {}
    for path in paths:
        result, troubles = run_file(path)
        results.append(result)
        name = os.path.basename(path)
        for message, source in troubles:
            key = reason_class(message)
            classes.setdefault(key, Trouble(reason=key)).note(name, source, examples)

    total_skipped = sum(r.skipped for r in results)
    blank = [r for r in results if r.blank]
    out = [
        f"{len(results)} file(s), {sum(r.lines for r in results)} line(s), "
        f"{total_skipped} skipped, {len(blank)} producing nothing",
        "",
    ]

    if classes:
        ranked = sorted(classes.values(), key=lambda t: (-t.count, t.reason))
        width = min(max(len(t.reason) for t in ranked), 64)
        out.append("what is missing, most used first")
        out.append("")
        for trouble in ranked:
            reason = trouble.reason if len(trouble.reason) <= width else trouble.reason[: width - 1] + "…"
            out.append(
                f"  {trouble.count:>5}  {reason:<{width}}  "
                f"({len(trouble.files)} file{'s' if len(trouble.files) > 1 else ''})"
            )
            for example in trouble.examples:
                out.append(f"         {example}")
        out.append("")

    out.append("per file")
    out.append("")
    width = max(len(os.path.basename(r.path)) for r in results) if results else 0
    for result in results:
        name = os.path.basename(result.path)
        if result.error:
            out.append(f"  {name:<{width}}  failed: {result.error}")
            continue
        note = "  <- nothing drawn" if result.items == 0 else ""
        out.append(
            f"  {name:<{width}}  {result.lines:>5} lines  {result.skipped:>4} skipped  "
            f"{result.frames:>3} frame(s){note}"
        )
    return "\n".join(out)
