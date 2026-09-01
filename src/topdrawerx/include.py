"""Reading one file from inside another -- ``SET FILE INPUT``.

Legacy files keep their numbers in separate files and pull them in::

    set order x dx y dy
    set file input run411.dat
    plot

The name is resolved relative to the file that mentions it, so a figure
directory stays portable: ``legacy/fig4/run411.top`` finds
``legacy/fig4/run411.dat`` from wherever you run topdrawerx.

Inclusion happens during *replay*, not when the file is loaded -- the same
choice ``READ`` and ``SET STYLE`` make.  The ``SET FILE INPUT`` line stays in
the log, so the session is still a script that refers to your data rather than
a copy of it, and re-running it picks up an edited data file.

Nesting works (the original advertised it), guarded against runaway depth and
against a file that includes itself.
"""

from __future__ import annotations

import pathlib

from .errors import TdxError
from .lexer import LineKind, classify, join_continuations
from .registry import COMMANDS

MAX_DEPTH = 8


def resolve(ctx, name: str) -> pathlib.Path:
    """Find an included file: beside its includer first, then the directory
    topdrawerx was started in."""
    candidate = pathlib.Path(name).expanduser()
    if candidate.is_absolute():
        return candidate
    for base in (ctx.base_dir, pathlib.Path.cwd()):
        if base is None:
            continue
        here = pathlib.Path(base) / candidate
        if here.is_file():
            return here
    return candidate  # let the caller report the failure with the name given


def include(ctx, name: str) -> None:
    """Execute the lines of *name* as though they were typed here."""
    path = resolve(ctx, name)
    stack = getattr(ctx, "include_stack", ())
    if len(stack) >= MAX_DEPTH:
        raise TdxError(f"included files nested more than {MAX_DEPTH} deep at {name!r}")
    resolved = path.resolve() if path.exists() else path
    if resolved in stack:
        raise TdxError(f"{name!r} includes itself")

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise TdxError(f"cannot read {name!r}: {exc.strerror or exc}") from None

    previous_base, previous_stack = ctx.base_dir, stack
    ctx.base_dir = path.parent
    ctx.include_stack = (*stack, resolved)
    try:
        _run_lines(ctx, text, path)
    finally:
        ctx.base_dir, ctx.include_stack = previous_base, previous_stack


def _run_lines(ctx, text: str, path: pathlib.Path) -> None:
    outer_lineno = ctx.lineno
    for lineno, raw in join_continuations(text):
        kind, tokens = classify(raw)
        if kind in (LineKind.BLANK, LineKind.COMMENT):
            continue
        try:
            if kind is LineKind.DATA:
                ctx.buffer.add_row([t.value for t in tokens])
                continue
            cmd = COMMANDS.resolve(tokens[0].text)
            cmd.handler(ctx, list(tokens[1:]))
        except TdxError as exc:
            where = f"{path.name} line {lineno}: {exc.message}"
            if not ctx.lenient:
                raise TdxError(where, outer_lineno) from None
            # One bad line inside a data file must not cost the whole file.
            ctx.warn(f"skipped in {where}")
        finally:
            ctx.lineno = outer_lineno
