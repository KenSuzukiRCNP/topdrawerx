"""The display list -- the boundary between language and graphics.

The interpreter never imports matplotlib.  It produces frames made of a small
set of primitives in data coordinates, and a backend turns those into pictures.
Two things fall out of that:

* a second backend (native SVG, an interactive canvas) can be added without
  touching a single command;
* tests compare a JSON dump of the display list, which is stable and readable,
  instead of comparing PNGs pixel by pixel.

Keep this vocabulary small.  If a new command needs a new primitive, that is a
design decision worth making explicitly.  Every primitive answers
:meth:`points`, which is all the automatic-limit code needs to know about it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .state import Border, Labels, Legend, Page, State, TITLE_SLOTS, Ticks


@dataclass
class Polyline:
    x: list[float]
    y: list[float]
    color: str = "black"
    width: float = 1.2
    dash: str = "solid"
    label: str | None = None
    kind: str = field(default="polyline", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        return list(self.x), list(self.y)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x": list(self.x),
            "y": list(self.y),
            "color": self.color,
            "width": self.width,
            "dash": self.dash,
            "label": self.label,
        }


@dataclass
class Markers:
    x: list[float]
    y: list[float]
    symbol: str = "circle"
    size: float = 5.0
    color: str = "black"
    fill: bool = False
    label: str | None = None
    kind: str = field(default="markers", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        return list(self.x), list(self.y)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x": list(self.x),
            "y": list(self.y),
            "symbol": self.symbol,
            "size": self.size,
            "color": self.color,
            "fill": self.fill,
            "label": self.label,
        }


@dataclass
class ErrorBars:
    x: list[float]
    y: list[float]
    dx: list[float] | None = None
    dy: list[float] | None = None
    color: str = "black"
    width: float = 1.0
    #: Cap length in points; 0 is a bare bar (SET BAR SIZE).
    cap: float = 0.0
    kind: str = field(default="errorbars", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        xs: list[float] = []
        ys: list[float] = []
        for i, (px, py) in enumerate(zip(self.x, self.y)):
            ex = self.dx[i] if self.dx else 0.0
            ey = self.dy[i] if self.dy else 0.0
            xs.extend([px - ex, px + ex])
            ys.extend([py - ey, py + ey])
        return xs, ys

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x": list(self.x),
            "y": list(self.y),
            "dx": list(self.dx) if self.dx else None,
            "dy": list(self.dy) if self.dy else None,
            "color": self.color,
            "width": self.width,
            "cap": self.cap,
        }


@dataclass
class Polygon:
    """A closed, optionally filled area — a filled histogram, a band."""

    x: list[float]
    y: list[float]
    color: str = "black"
    width: float = 1.2
    dash: str = "solid"
    facecolor: str | None = None
    hatch: str = "none"
    label: str | None = None
    kind: str = field(default="polygon", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        return list(self.x), list(self.y)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x": list(self.x),
            "y": list(self.y),
            "color": self.color,
            "width": self.width,
            "dash": self.dash,
            "facecolor": self.facecolor,
            "hatch": self.hatch,
            "label": self.label,
        }


@dataclass
class Box:
    """A rectangle in data coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float
    color: str = "black"
    width: float = 1.2
    dash: str = "solid"
    facecolor: str | None = None
    hatch: str = "none"
    kind: str = field(default="box", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        return [self.x0, self.x1], [self.y0, self.y1]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "color": self.color,
            "width": self.width,
            "dash": self.dash,
            "facecolor": self.facecolor,
            "hatch": self.hatch,
        }


@dataclass
class Arrow:
    """An arrow from (x0, y0) to (x1, y1) in data coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float
    color: str = "black"
    width: float = 1.2
    head: bool = True
    kind: str = field(default="arrow", init=False)

    def points(self) -> tuple[list[float], list[float]]:
        return [self.x0, self.x1], [self.y0, self.y1]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x0": self.x0,
            "y0": self.y0,
            "x1": self.x1,
            "y1": self.y1,
            "color": self.color,
            "width": self.width,
            "head": self.head,
        }


@dataclass
class Text:
    """Text at a point, in one of three coordinate systems.

    ``data`` (the default) is the reading you almost always want: the text
    belongs to a feature of the plot and should follow it when the limits
    change.  ``frame`` is 0-1 across the frame, for text that belongs to a
    corner.  ``page`` is inches from the bottom left of the paper, which is
    what the original meant by a bare pair of numbers.
    """

    x: float
    y: float
    text: str
    size: float | None = None
    angle: float = 0.0
    color: str = "black"
    align: str = "left"
    #: "data" | "frame" | "page"
    coords: str = "data"
    kind: str = field(default="text", init=False)

    @property
    def frame_coords(self) -> bool:
        return self.coords == "frame"

    def points(self) -> tuple[list[float], list[float]]:
        """Only data coordinates can influence the automatic limits."""
        if self.coords != "data":
            return [], []
        return [self.x], [self.y]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "x": self.x,
            "y": self.y,
            "text": self.text,
            "size": self.size,
            "angle": self.angle,
            "color": self.color,
            "align": self.align,
            "coords": self.coords,
        }


Item = Polyline | Markers | ErrorBars | Polygon | Box | Arrow | Text


@dataclass
class Frame:
    """One picture: axes settings, titles and the things drawn on them."""

    items: list[Item] = field(default_factory=list)
    xlim: tuple[float, float] | None = None
    ylim: tuple[float, float] | None = None
    xlog: bool = False
    ylog: bool = False
    titles: dict[str, str] = field(default_factory=dict)
    font: str = "serif"
    font_size: float | None = None
    ticks: Ticks = field(default_factory=Ticks)
    labels: Labels = field(default_factory=Labels)
    border: Border = field(default_factory=Border)
    legend: Legend = field(default_factory=Legend)
    #: Where this frame goes on the page.  ``zone`` and ``window`` are what the
    #: user asked for; ``rect`` is what :func:`layout` worked out, in fractions
    #: of the page, and is what a backend actually uses.
    page: Page = field(default_factory=Page)
    zone: tuple[int, int] | None = None
    window: tuple[float, float, float, float] | None = None
    page_break: bool = False
    rect: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    #: Set by ``PLOT AXIS``: draw this frame even though nothing was plotted in
    #: it.  A bare scale laid over a panel is a frame with no data in it.
    axis_only: bool = False

    def add(self, item: Item) -> None:
        self.items.append(item)

    @property
    def empty(self) -> bool:
        return not self.items and not self.titles and not self.axis_only

    def apply_state(self, state: State) -> None:
        """Copy the final graphics state onto the frame.

        Called when the frame closes, which is why ``SET LIMITS`` typed after a
        ``PLOT`` still applies to it.
        """
        self.xlim = state.x.limits()
        self.ylim = state.y.limits()
        self.xlog = state.x.log
        self.ylog = state.y.log
        self.titles = {k: v for k, v in state.titles.items() if k in TITLE_SLOTS}
        self.font = state.style.font
        self.font_size = state.style.font_size
        self.ticks = state.ticks.copy()
        self.labels = state.labels.copy()
        self.border = state.border.copy()
        self.legend = state.legend.copy()
        self.page = state.page.copy()
        self.zone = state.zone
        self.window = state.window

    # -- limits ---------------------------------------------------------
    def data_bounds(self) -> tuple[float, float, float, float] | None:
        xs: list[float] = []
        ys: list[float] = []
        for item in self.items:
            ix, iy = item.points()
            xs.extend(ix)
            ys.extend(iy)
        if not xs or not ys:
            return None
        return min(xs), max(xs), min(ys), max(ys)

    def resolved_limits(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """Limits actually used for drawing, filling in whatever is automatic."""
        bounds = self.data_bounds()
        xlim = self.xlim or (_pad(bounds[0], bounds[1], self.xlog) if bounds else (0.0, 1.0))
        ylim = self.ylim or (_pad(bounds[2], bounds[3], self.ylog) if bounds else (0.0, 1.0))
        return xlim, ylim

    def stray_text(self) -> int:
        """How many placed strings in data coordinates fall outside the frame.

        Almost always a misread old file: the original measured a bare pair of
        numbers in inches on the paper, tdx reads them as data, and a block of
        fit results meant for the margin ends up nowhere.  Only checked against
        limits the user set, since automatic limits are computed *from* the
        text and so can never exclude it.
        """
        if self.xlim is None and self.ylim is None:
            return 0
        stray = 0
        for item in self.items:
            if not isinstance(item, Text) or item.coords != "data":
                continue
            if self.xlim and not (self.xlim[0] <= item.x <= self.xlim[1]):
                stray += 1
            elif self.ylim and not (self.ylim[0] <= item.y <= self.ylim[1]):
                stray += 1
        return stray

    def to_dict(self) -> dict:
        xlim, ylim = self.resolved_limits()
        return {
            "xlim": list(xlim),
            "ylim": list(ylim),
            "xlog": self.xlog,
            "ylog": self.ylog,
            "auto_xlim": self.xlim is None,
            "auto_ylim": self.ylim is None,
            "titles": dict(self.titles),
            "font": self.font,
            "font_size": self.font_size,
            "ticks": self.ticks.to_dict(),
            "labels": self.labels.to_dict(),
            "border": self.border.to_dict(),
            "legend": self.legend.to_dict(),
            "page": self.page.to_dict(),
            "zone": list(self.zone) if self.zone else None,
            "window": list(self.window) if self.window else None,
            "rect": [round(v, 6) for v in self.rect],
            "axis_only": self.axis_only,
            "items": [item.to_dict() for item in self.items],
        }


def _pad(lo: float, hi: float, log: bool, frac: float = 0.05) -> tuple[float, float]:
    """Round data bounds outward a little so points do not sit on the frame."""
    if log:
        # Snap automatic log limits to whole decades: a half-labelled decade is
        # the classic ugly default, and it is what people fix by hand.
        import math

        lo = max(lo, 1e-300)
        hi = max(hi, lo * 1.0000001)
        return 10 ** math.floor(math.log10(lo)), 10 ** math.ceil(math.log10(hi))
    if hi == lo:
        pad = abs(hi) * frac or 0.5
        return lo - pad, hi + pad
    pad = (hi - lo) * frac
    return lo - pad, hi + pad


# -- page layout --------------------------------------------------------
#: Margins of a frame inside its cell, as fractions of the cell.  Chosen so a
#: full-page frame leaves room for labels and titles on the left and bottom.
MARGINS = (0.15, 0.14, 0.05, 0.07)  # left, bottom, right, top


@dataclass
class PageLayout:
    """One physical page and the frames placed on it."""

    size: tuple[float, float]
    frames: list[Frame] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"size": list(self.size), "frames": [f.to_dict() for f in self.frames]}


def _inset(cell: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Pull a cell in by the standard margins, in fractions of that cell."""
    x0, y0, x1, y1 = cell
    w, h = x1 - x0, y1 - y0
    left, bottom, right, top = MARGINS
    return (x0 + left * w, y0 + bottom * h, x1 - right * w, y1 - top * h)


def _cell(zone: tuple[int, int], index: int) -> tuple[float, float, float, float]:
    """The *index*-th cell of a zone grid, filling left to right, top to bottom."""
    cols, rows = zone
    col, row = index % cols, index // cols
    return (col / cols, 1.0 - (row + 1) / rows, (col + 1) / cols, 1.0 - row / rows)


def layout(frames: list[Frame]) -> list[PageLayout]:
    """Place frames onto pages, filling in each frame's ``rect``.

    Three ways a frame gets its place, in order of precedence:

    * ``SET WINDOW`` — an exact rectangle in inches, used as given;
    * ``ZONE`` — the next free cell of the grid, a new page when it fills;
    * neither — one frame per page, inset by the standard margins.

    The zone in force is the one recorded on each frame, so a ``ZONE`` typed
    later in the session lays out every frame that closed after it.
    """
    pages: list[PageLayout] = []
    current: PageLayout | None = None
    cursor = 0
    zone_in_use: tuple[int, int] | None = None

    def start_page(frame: Frame) -> PageLayout:
        page = PageLayout(size=(frame.page.width, frame.page.height))
        pages.append(page)
        return page

    for frame in frames:
        if frame.empty and len(frames) > 1:
            continue  # a trailing empty frame is not a blank page
        size = (frame.page.width, frame.page.height)
        needs_page = (
            current is None
            or frame.page_break
            or size != current.size
            or (frame.zone != zone_in_use and frame.window is None)
        )
        if frame.window is not None:
            if current is None or frame.page_break or size != current.size:
                current = start_page(frame)
            x0, y0, x1, y1 = frame.window
            width, height = frame.page.width, frame.page.height
            frame.rect = (
                min(x0, x1) / width,
                min(y0, y1) / height,
                max(x0, x1) / width,
                max(y0, y1) / height,
            )
            current.frames.append(frame)
            continue

        if frame.zone is None:
            current = start_page(frame)
            zone_in_use, cursor = None, 0
            frame.rect = _inset((0.0, 0.0, 1.0, 1.0))
            current.frames.append(frame)
            continue

        cols, rows = frame.zone
        if needs_page or cursor >= cols * rows:
            current = start_page(frame)
            zone_in_use, cursor = frame.zone, 0
        frame.rect = _inset(_cell(frame.zone, cursor))
        cursor += 1
        current.frames.append(frame)

    return pages
