# Changelog

Versions follow the milestones the project was built in. Until 1.0 the command
grammar may still change; anything that does change is listed here.

## Unreleased — legacy file support

Driven by a corpus of real 1990s–2010s `.top` files rather than by the manual:
the ranking of what to implement comes from running them.

- `SET FILE INPUT <file>` reads another file here — the idiom nearly every old
  file uses to keep its numbers next door. `INCLUDE '<file>'` is tdx's own
  spelling of the same thing. The included file may hold data, commands or
  both, so the common practice of factoring a figure's axes and labels into a
  shared `_frame.top` works. Names resolve beside the file that mentions them,
  then in the current directory, so a figure directory can be moved or run
  from anywhere. Nesting works; a cycle and runaway depth are errors.
  Inclusion happens at replay, so the session stays a script that *refers* to
  your data: re-running picks up an edited data file.
- `READ` now resolves its file name the same way, and reports an unreadable
  file as a normal error instead of an exception.
- `tdx --report <files>` runs the files leniently and ranks what they needed
  that tdx does not have, most used first, with examples and a per-file line.
  Unlike `--check`, which only reads the first word of each line, it sees
  qualifiers, symbol codes and data that never arrived — and it follows
  includes. This is what the roadmap is now made of.
- A line starting with `(` is a comment, as in the original, where a block was
  disabled by putting one in front of every line. A line ending in `\`
  continues on the next one.

Spellings old files use, each one a row in that report:

- **Colours as qualifiers**: `JOIN RED`, `PLOT GREEN`, `HISTOGRAM CYAN`,
  `TITLE ... RED` draw this one thing in that colour without disturbing the
  `SET COLOR` the rest of the figure uses. Only the plotter's pen colours are
  accepted here, so an unknown qualifier is still an error rather than
  silently becoming a colour; `SET COLOR` still takes any colour name.
- **Line patterns**: `DOT` means dots (it sat exactly between `DOTS` and
  `DOTDASH` for the prefix matcher), and `JOIN 1` / `SET PATTERN 2` take the
  plotter's pattern numbers.
- `SET SYMBOL 9P SIZE=1` — the second legacy marker set, and `SIZE` on the
  same line. A size of zero draws no symbol, which is how a file plots a fit
  without its points.
- `SET AXIS ALL OFF`, `SET AXIS BOTTOM ON` draw or hide the frame's own four
  lines, separately from the ticks — a stacked pair of panels usually wants
  the ticks on the shared edge but only one line down it. `PERMANENT` works as
  it does for `SET TICKS`.
- `PLOT AXIS` draws a frame with nothing in it, which is how a second scale is
  laid over a panel.
- `SET BAR SIZE <n>` puts caps of that size on the error bars; the default
  stays a bare bar.
- `SET WINDOW X 1 TO 5` on its own line, one axis at a time. A window that
  reaches past the page now grows the page instead of cropping the figure:
  old files were written for the plotter's ten-inch paper.
- `FIT POLY ORDER=1 CURVE NONLINEAR LIMITED FROM 0 TO 5E5`: `ORDER=` is the
  degree, the method words are accepted (tdx has one method per model), and
  `CURVE` hands the fitted curve to the next verb instead of drawing it — so
  the original's `FIT ... CURVE` / `JOIN` pair works, and the line takes
  `JOIN`'s colour and pattern. The columns declared by `SET ORDER` survive it,
  because the file usually re-reads its data straight afterwards.
- `SET SCALE Z LOG` and `SET CHARACTER` are noted and ignored; a bare number
  after `SET FONT DUPLEX` was the plotter's stroke count, not a size, and is
  ignored rather than guessed at.
- A `SIZE` below 5 is read as a multiple of the base text size rather than as
  points. The original measured text in character heights, so its files are
  full of `SIZE=1.5`, and nobody has ever wanted 1.5-point type.
`CASE` lines, corrected against real files rather than against the transcribed
table — the corpus is the better authority, and all three of these were wrong:

- The sub/superscript controls were the wrong way round. `0` opens a
  **superscript** and `1` closes it; `2` opens a subscript and `3` closes it.
  Every shift in the corpus reads correctly only this way — `031He` is ³He,
  `d021S` is d²σ, `01161Sn` is ¹¹⁶Sn.
- The shifts **nest**: `T2031He3` is T with ³He as its subscript, the kinetic
  energy of ³He. A character now records which shifts it sits inside rather
  than one flag, and a missing closing control ends one level instead of
  running to the end of the title.
- Case `C` selects the shift controls (as `X` does) and case `H` upper-case
  Greek (as `F` does) — that is what files use them for, whatever the table
  called them. `Ω` in `dEdW` and `μ` in `[Mb/sr]` come out right now.

`examples/legacy_case.top` uses the corrected shift codes; the figure it makes
is unchanged.

- **One deliberate difference.** `TITLE <x> <y> '<text>'` places the text in
  *data* coordinates; the original measured a bare pair of numbers in inches
  on the paper. Data coordinates are what you want when typing, and a label
  that does not follow its peak when the limits change is a nuisance. `DATA`,
  `FRAME` (0–1 across the frame) and `PAGE` (inches) all say it explicitly,
  and when placed text falls outside limits you set, tdx says so and suggests
  `PAGE` rather than losing it silently.
- **Fixed**: in a lenient run, an error raised below the command handler (a
  malformed data row, a fit that would not converge) carried no line number,
  so the run could not tell which line to skip and gave up on the whole file.
  One bad line used to cost a whole figure.

## 0.6.2 — fits and splines

0.6.0 and 0.6.1 were tagged but never published: the version strings in
`pyproject.toml`, `src/topdrawerx/__init__.py` and `CITATION.cff` had drifted
apart, and the release workflow refused to publish a tag that disagreed with
the package. A test now checks that the three agree. 0.6.2 is 0.6.0's content,
plus re-rendered example images.

- `FIT LINE | POLY <n> | GAUSSIAN | EXPONENTIAL [FROM <x> TO <x>] [POINTS <n>]
  [NODRAW]` fits the data in the buffer, draws the curve and prints the
  parameters with their errors and χ²/ndf. A `DY` column makes the fit
  weighted. `FROM`/`TO` restrict both the fit and the drawn curve.
- `SPLINE [POINTS <n>]` draws a natural cubic spline *through* the points —
  a drawing aid, not a model.
- Results are also on the session as `session.fits` for the Python API, and
  anything a command prints now reaches the REPL and the CLI.
- numpy is now an explicit dependency (it always arrived with matplotlib).
  scipy is optional, in the `fit` extra: without it, gaussian and exponential
  fits fall back to a log-linearised fit, which is a real fit but weights the
  points differently — it says so, every time.
- **Fixed**: a `SET TICKS`/`SET LABELS` change made after a style had set its
  settings `PERMANENT` was itself treated as permanent, so a one-frame tweak
  silently applied to every later frame. The permanent baseline and the
  current frame's settings are now kept apart.
- **Fixed**: `docs/reference.md` no longer carries the version, so a version
  bump cannot make it stale.

## 0.5.1 — added DOI, ORCID

- DOI added in the CITATION.cff
- ORCID added in the CITATION.cff
  
## 0.5.0 — panels, and a rename

- **Renamed**: the package is now `topdrawerx` (`pip install topdrawerx`,
  `import topdrawerx`). The command you type is still `tdx`. The plain name
  `tdx` was taken on PyPI by an unrelated package.
- `ZONE <cols> <rows>` divides the page into equal cells; each `NEW FRAME`
  takes the next one, and a new page starts when the grid fills.
- `SET WINDOW X <x0> TO <x1> Y <y0> TO <y1>` places a frame exactly, in inches.
  Adjacent windows touch, which is how a ratio panel shares an axis.
- `SET PAGE <width> <height>` sets the page; `NEW PAGE` ends one early.
- `!` and `;` now start a comment part-way along a line, not only at the start.
  (`#` still only comments at the start of a line, because colours are
  written `#ff8800`.)
- Layout runs at the end of every replay, so a `ZONE` typed late rearranges the
  frames that follow it.

## 0.4.0 — speed, a key, and styles

- **Loading is no longer quadratic.** Reading a file replayed the whole log
  after every line: 1 000 points took 2.6 s and 10 000 took minutes. Loading is
  now batched into one replay — 10 000 points in about 70 ms — with a
  regression test.
- **Renamed, to match the manual**: `LIST` lists the data points in the buffer;
  `HISTORY` lists the command log; `CLEAR` starts a new frame keeping every
  setting; `FLUSH` throws away the data buffer; `STOP` joins `EXIT` and `QUIT`.
- `LEGEND '<text>'` names the thing just drawn; `LEGEND TOP RIGHT`, `LEGEND AT
  <x> <y>`, `LEGEND OFF`, `LEGEND BOX` place it. Entries carry the real symbol
  and line style.
- `SET STYLE <name>` runs a style — a script of `SET` commands. Built in:
  `classic`, `paper`, `talk`, `poster`, `notebook`. `SAVE STYLE '<name>'` writes
  the current settings to `~/.config/tdx/styles/`, which shadows the built-ins.
- `SET PALETTE OKABE|BRIGHT|GRAYS|NONE` cycles a colour per dataset (not per
  verb, so `PLOT` then `JOIN` keep one colour). `SET COLOR` turns cycling off.
- `SET FONT <family> SIZE <points>`.

## 0.3.0 — axis furniture, annotations, fills

- `SET TICKS [SIZE <inches>] [LONG <ratio>] [IN|OUT] [ALL|X|Y|TOP|...] [ON|OFF]
  [PERMANENT]` and `SET LABELS [SIZE <points>] ... [PERMANENT]`. Without
  `PERMANENT` they apply to the current frame only, as in the original.
- `TITLE <x> <y> '<text>' [SIZE n] [ANGLE n] [CENTER]` places text at data
  coordinates; `TITLE FRAME <fx> <fy> '<text>'` uses frame coordinates.
- `BOX` and `ARROW`, each in two forms: explicit coordinates, or one per data
  point — systematic error boxes from `DX`/`DY`, and upper limits from
  `ARROW DOWN`.
- `SET HATCH` and `HISTOGRAM FILL`.
- `=` is treated as a separator, so `SET TICKS SIZE=0.06` parses.

## 0.2.0 — CASE lines, fonts, legacy symbols

- `CASE` lines are converted into modern text on the way in: Greek (`G`/`F`),
  sub- and superscripts (`X`), lower case (`L`), maths (`M`), arrows (`W`),
  physics (`K`). The remaining sets are recognised, warned about once, and left
  as typed.
- `MORE` appends to the title just given, and `CASE` can follow it.
- `SET FONT` maps the plotter names (`DUPLEX`, `SIMPLEX`, ...) onto real
  families, and passes anything else through.
- The legacy marker codes (`SET SYMBOL 5O`, `PLOT 8O`) work.

## 0.1.0 — the first working milestone

- The language: a lexer that tells data lines from commands, a command registry
  with unique-prefix abbreviation, and a session that replays its whole command
  log after every command — so settings apply retroactively, `UNDO` works, and
  `SAVE '<file>.tdx'` writes a script that reproduces the figure.
- Commands: `SET LIMITS / SCALE / ORDER / SYMBOL / PATTERN / COLOR / SIZE /
  WIDTH / FILL`, `PLOT`, `JOIN`, `HISTOGRAM`, `TITLE`, `READ`, `NEW FRAME`,
  and the meta commands `HELP`, `SHOW`, `UNDO`, `SAVE`, `EXIT`.
- An interactive REPL with a live window, batch rendering to PDF/PNG/SVG, and
  `--check` to report what a directory of legacy files would need.
