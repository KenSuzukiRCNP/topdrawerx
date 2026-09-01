"""Text handling: Unicode first, maths where you want it, CASE for legacy.

Everything that can end up on the page as characters goes through here.  Three
front ends, and they all end in the same place — an ordinary modern tdx title
string, Unicode with ``$maths$`` where a shift or a symbol needs it:

1. a legacy ``CASE`` line — per-character character sets, §12 of the manual;
2. ``$...$`` — handed to the maths renderer, e.g. ``'$\\sigma_{tot}$'``;
3. anything else — literal Unicode, so ``'dσ/dΩ (μb/sr)'`` simply works.

That CASE lands *in* the modern syntax rather than beside it is the point: the
conversion happens once, in :func:`apply_case`, and nothing downstream — not
``SHOW``, not the backends — needs to know a title came from a 1980s file.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .charsets import CASE_SETS, SHIFTS, SHIFT_CASES, UNIMPLEMENTED_CASES

#: Characters mathtext treats as markup and must be escaped in a literal run.
_TEX_SPECIAL = "\\#$%&_^{}~"


@dataclass
class Run:
    """A stretch of text with one style."""

    text: str
    math: bool = False

    def to_dict(self) -> dict:
        return {"text": self.text, "math": self.math}


@dataclass
class Piece:
    """One converted character: how to print it, and how to spell it in TeX."""

    display: str
    tex: str
    #: The shifts this character sits inside, outermost first -- ``()`` on the
    #: baseline, ``("sup",)`` in a superscript, ``("sub", "sup")`` in a
    #: superscript inside a subscript.  A tuple rather than a flag because the
    #: shifts nest: T2031He3 is the kinetic energy of ³He.
    shift: tuple[str, ...] = ()


def _tex_escape(text: str) -> str:
    out = []
    for ch in text:
        if ch in _TEX_SPECIAL:
            out.append("\\" + ch)
        elif ch == " ":
            out.append("\\ ")
        else:
            out.append(ch)
    return "".join(out)


def apply_case(title: str, case: str, warn: Callable[[str], None] | None = None) -> str:
    """Convert a legacy title plus its ``CASE`` line into a modern tdx title.

    The case string is lined up character by character with the title; it may
    be shorter (the rest is Roman) or longer (the excess is ignored).  Anything
    tdx cannot do is reported through *warn* and left as the original
    character, so a title never disappears because of one exotic case letter.
    """
    say = warn or (lambda message: None)
    padded = case.ljust(len(title))
    pieces: list[Piece] = []
    shift: tuple[str, ...] = ()
    complained: set[str] = set()

    for ch, code in zip(title, padded):
        upper = code.upper()
        if code == " ":
            pieces.append(Piece(ch, ch, shift))
            continue
        if upper == "L":
            pieces.append(Piece(ch.lower(), ch.lower(), shift))
            continue
        if upper in SHIFT_CASES:
            if ch not in SHIFTS:
                say(f"CASE {upper}: {ch!r} is not a shift control (0-3), ignored")
                continue
            if ch == "0":
                shift = (*shift, "sup")
            elif ch == "2":
                shift = (*shift, "sub")
            else:
                # A closing control ends its own kind of shift, and anything
                # opened inside it: a file that forgets a control should lose
                # one level, not the rest of the title.
                kind = "sup" if ch == "1" else "sub"
                if kind in shift:
                    shift = shift[: shift.index(kind)]
            continue
        table = CASE_SETS.get(upper)
        if table is not None:
            entry = table.get(ch.upper())
            if entry is None:
                say(f"CASE {upper}: no character {ch!r} in that set, left as typed")
                pieces.append(Piece(ch, ch, shift))
                continue
            pieces.append(Piece(entry[0], entry[1], shift))
            continue
        if upper in UNIMPLEMENTED_CASES and upper not in complained:
            complained.add(upper)
            say(f"CASE {upper} ({UNIMPLEMENTED_CASES[upper]}) is not implemented yet")
        elif upper not in UNIMPLEMENTED_CASES and upper not in complained:
            complained.add(upper)
            say(f"CASE {upper}: unknown character set, left as typed")
        pieces.append(Piece(ch, ch, shift))

    return _assemble(pieces)


def _assemble(pieces: list[Piece]) -> str:
    """Join converted characters, wrapping shifted stretches in maths."""
    out: list[str] = []
    i = 0
    while i < len(pieces):
        shifted = bool(pieces[i].shift)
        run = []
        while i < len(pieces) and bool(pieces[i].shift) == shifted:
            run.append(pieces[i])
            i += 1
        if not shifted:
            out.append("".join(p.display for p in run))
        else:
            out.append("$" + _nest(run, 0) + "$")
    return "".join(out)


def _level(piece: Piece, depth: int) -> str | None:
    """The shift *piece* is in at *depth*, or None if it is not that deep."""
    return piece.shift[depth] if len(piece.shift) > depth else None


def _nest(pieces: list[Piece], depth: int) -> str:
    """TeX for a stretch of shifted characters, one nesting level at a time."""
    out: list[str] = []
    i = 0
    while i < len(pieces):
        kind = _level(pieces[i], depth)
        run = []
        while i < len(pieces) and _level(pieces[i], depth) == kind:
            run.append(pieces[i])
            i += 1
        if kind is None:
            out.append(
                "".join(p.tex if p.tex != p.display else _tex_escape(p.display) for p in run)
            )
            continue
        # mathtext will not take a script that follows nothing, so give it an
        # empty group to hang on: {}^{3} rather than ^{3}.
        lead = "{}" if not out and depth else ""
        out.append(lead + ("^{%s}" if kind == "sup" else "_{%s}") % _nest(run, depth + 1))
    return "".join(out)


def _split(text: str) -> list[Run] | None:
    """Split on unescaped ``$``; return ``None`` if the delimiters don't pair."""
    runs: list[Run] = []
    buf: list[str] = []
    math = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] == "$":
            buf.append("$")
            i += 2
            continue
        if ch == "$":
            if buf:
                runs.append(Run("".join(buf), math))
                buf = []
            math = not math
            i += 1
            continue
        buf.append(ch)
        i += 1
    if math:
        return None
    if buf:
        runs.append(Run("".join(buf), False))
    return runs


def parse(text: str) -> list[Run]:
    """Split *text* into literal and ``$maths$`` runs.

    An odd number of ``$`` means the user meant a literal dollar sign rather
    than maths, so the whole string is taken literally.
    """
    runs = _split(text)
    if runs is None:
        return [Run(text.replace("\\$", "$"), False)]
    return runs


def to_matplotlib(text: str) -> str:
    """Render runs into a single matplotlib-safe string.

    matplotlib parses ``$...$`` itself, so the job here is only to protect the
    literal parts: a stray ``$`` would otherwise open a maths group.
    """
    out: list[str] = []
    for run in parse(text):
        if run.math:
            out.append(f"${run.text}$")
        else:
            out.append(run.text.replace("$", r"\$"))
    return "".join(out)
