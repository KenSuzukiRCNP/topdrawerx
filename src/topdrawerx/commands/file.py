"""``SET FILE INPUT`` and ``INCLUDE`` -- reading one file from inside another.

Legacy `.top` files almost always keep their numbers next door::

    set order x dx y dy
    set file input run411.dat
    plot

and the larger ones factor the furniture out the same way, with a
``..._frame.top`` and a ``..._labels.top`` pulled into several figures.  Both
are the same operation: run that file's lines here.  See
:mod:`topdrawerx.include` for the resolution and nesting rules.

``INCLUDE`` is tdx's own spelling of it, and the one worth typing; ``SET FILE
INPUT`` is kept because thirty years of files say it.
"""

from __future__ import annotations

from ..errors import ArgumentError
from ..include import include
from ..lexer import Token
from ..registry import COMMANDS, SETTERS
from ..session import Context


def _name(args: list[Token], usage: str) -> str:
    """The file name in *args*, quoted or bare."""
    if not args:
        raise ArgumentError(f"{usage} needs a file name")
    if len(args) > 1:
        extra = " ".join(t.text for t in args[1:])
        raise ArgumentError(f"{usage}: unexpected {extra!r} after the file name")
    return args[0].text


@SETTERS.define("FILE", min_abbrev=3, usage="SET FILE INPUT <file>")
def set_file(ctx: Context, args: list[Token]) -> None:
    """Read another file here — data, commands, or both."""
    if not args:
        raise ArgumentError("SET FILE needs INPUT and a file name")
    what = args[0].upper
    if not args[0].is_word or not "INPUT".startswith(what):
        # SET FILE OUTPUT / MESSAGE / TERMINAL steered a 1978 tape drive.  The
        # output file comes from the name you SAVE to now, so say so and go on.
        ctx.warn(f"SET FILE {what} accepted and ignored -- SAVE decides where output goes")
        ctx.state.ignored["FILE"] = " ".join(t.text for t in args)
        return
    include(ctx, _name(args[1:], "SET FILE INPUT"))


@COMMANDS.define("INCLUDE", min_abbrev=3, usage="INCLUDE '<file>'")
def cmd_include(ctx: Context, args: list[Token]) -> None:
    """Run another file's lines here (same as SET FILE INPUT)."""
    include(ctx, _name(args, "INCLUDE"))
