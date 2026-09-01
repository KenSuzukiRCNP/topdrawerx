"""Spellings old .top files use, and what tdx makes of them.

Each test here corresponds to a line that appeared in a real file and that
``tdx --report`` ranked; the docstrings say what the line was.
"""

import pytest

from topdrawerx import Session
from topdrawerx.display import Markers, Polyline, Text
from topdrawerx.errors import ArgumentError


def run(script: str) -> Session:
    session = Session()
    session.run(script)
    return session


DATA = "SET ORDER X Y DY\n1 2 0.1\n2 4 0.1\n3 6 0.1\n"


# -- colours as qualifiers ----------------------------------------------
def test_join_takes_a_colour():
    """join red"""
    assert run(DATA + "JOIN RED\n").frame.items[-1].color == "red"


def test_join_still_takes_a_pattern():
    assert run(DATA + "JOIN DASHES\n").frame.items[-1].dash == "dashes"


def test_join_takes_both():
    line = run(DATA + "JOIN DOTS MAGENTA\n").frame.items[-1]
    assert (line.dash, line.color) == ("dots", "magenta")


def test_a_colour_on_a_verb_does_not_change_the_setting():
    """The next verb goes back to the colour the figure is being drawn in."""
    session = run("SET COLOR BLUE\n" + DATA + "JOIN RED\n" + DATA + "JOIN\n")
    assert session.frame.items[-1].color == "blue"
    assert session.state.style.color == "blue"


def test_plot_and_histogram_take_a_colour_too():
    assert run(DATA + "PLOT GREEN\n").frame.items[-1].color == "green"
    assert run(DATA + "HISTOGRAM CYAN\n").frame.items[-1].color == "cyan"


def test_an_unknown_qualifier_is_still_an_error():
    """A colour word must not become a wastebasket for anything unrecognised."""
    with pytest.raises(ArgumentError):
        Session().run(DATA + "JOIN CHARTREUSE\n")


# -- line patterns ------------------------------------------------------
def test_dot_means_dots():
    """join dot — exactly between DOTS and DOTDASH for a prefix matcher."""
    assert run(DATA + "JOIN DOT\n").frame.items[-1].dash == "dots"


def test_a_numbered_pattern():
    """join 1"""
    assert run(DATA + "JOIN 1\n").frame.items[-1].dash == "solid"
    assert run(DATA + "JOIN 3\n").frame.items[-1].dash == "dashes"


def test_an_unnumbered_pattern_is_an_error():
    with pytest.raises(ArgumentError):
        Session().run(DATA + "JOIN 9\n")


def test_set_pattern_takes_a_number_as_well():
    assert run("SET PATTERN 2\n").state.style.dash == "dots"


# -- symbols ------------------------------------------------------------
def test_the_second_marker_set():
    """set symbol 9P size=1 — the P set, read for its shape like the O set."""
    session = run("SET SYMBOL 9P SIZE=1\n")
    assert session.state.style.symbol == "octagon"
    assert session.state.style.size == pytest.approx(1.0)


def test_symbol_size_zero_draws_nothing_visible():
    """set symbol 1P size=0 — how a file plots a fit without its points."""
    session = run("SET SYMBOL 1P SIZE=0\n" + DATA + "PLOT\n")
    marker = next(i for i in session.frame.items if isinstance(i, Markers))
    assert marker.size == 0.0


def test_symbol_size_needs_a_number():
    with pytest.raises(ArgumentError):
        Session().execute("SET SYMBOL 9P SIZE")


# -- placed text --------------------------------------------------------
def test_title_data_coordinates():
    """title 140.0 52.7 data 'angle limited'"""
    item = run("TITLE 140.0 52.7 DATA 'angle limited'\n").frame.items[-1]
    assert isinstance(item, Text)
    assert item.coords == "data"


def test_title_page_coordinates_do_not_move_the_limits():
    """Text pinned to the paper must not drag the automatic axis range."""
    session = run(DATA + "PLOT\nTITLE 9.4 8.5 PAGE 'chi square 70.0'\n")
    xlim, _ = session.frame.resolved_limits()
    assert xlim[1] < 9.0


def test_title_takes_a_colour():
    """title 9.4 7.5 "1s position" size=1.0 red"""
    item = run("TITLE 9.4 7.5 'x' SIZE=1.0 RED\n").frame.items[-1]
    assert item.color == "red"


def test_a_small_size_is_a_multiple_not_points():
    """size=1.5 meant one and a half character heights, not 1.5-point type."""
    item = run("TITLE 1 2 'x' SIZE=1.5\n").frame.items[-1]
    assert item.size == pytest.approx(18.0)


def test_a_real_point_size_is_left_alone():
    assert run("TITLE 1 2 'x' SIZE 14\n").frame.items[-1].size == pytest.approx(14.0)


def test_a_side_is_still_a_side():
    assert run("TITLE BOTTOM 'p (GeV/c)'\n").state.titles["BOTTOM"] == "p (GeV/c)"


def test_an_unknown_title_word_is_still_an_error():
    with pytest.raises(ArgumentError):
        Session().execute("TITLE SIDEWAYS 'x'")


# -- the frame's own lines ----------------------------------------------
def test_set_axis_off():
    """set axis all off"""
    assert run("SET AXIS ALL OFF\n").state.border.on == {
        "TOP": False,
        "BOTTOM": False,
        "LEFT": False,
        "RIGHT": False,
    }


def test_set_axis_one_side_on():
    """set axis  bottom on"""
    border = run("SET AXIS ALL OFF\nSET AXIS BOTTOM ON\n").state.border
    assert border.on == {"TOP": False, "BOTTOM": True, "LEFT": False, "RIGHT": False}


def test_the_axis_is_independent_of_the_ticks():
    session = run("SET AXIS ALL OFF\n")
    assert all(session.state.ticks.on.values())


def test_the_axis_reaches_the_frame_and_resets():
    session = run("SET AXIS TOP OFF\n" + DATA + "PLOT\nNEW FRAME\n")
    assert session.frames[0].border.on["TOP"] is False
    assert session.state.border.on["TOP"] is True


def test_permanent_axis_survives_a_new_frame():
    session = run("SET AXIS ALL OFF PERMANENT\nNEW FRAME\n")
    assert session.state.border.on["LEFT"] is False


# -- error bar caps -----------------------------------------------------
def test_set_bar_size():
    """set bar size 0"""
    session = run("SET BAR SIZE 3\n" + DATA + "PLOT\n")
    bars = session.frame.items[0]
    assert bars.cap == pytest.approx(3.0)


def test_bars_have_no_caps_by_default():
    assert run(DATA + "PLOT\n").frame.items[0].cap == 0.0


def test_set_bar_needs_a_number():
    with pytest.raises(ArgumentError):
        Session().execute("SET BAR SIZE")


# -- accepted and ignored ------------------------------------------------
def test_set_character_is_accepted():
    """set character comment "#" — '#' already starts a comment."""
    session = run('SET CHARACTER COMMENT "#"\n')
    assert session.warnings


def test_set_scale_z_is_noted_not_refused():
    """set scale z log — there is no third axis yet."""
    session = run("SET SCALE Z LOG\n")
    assert session.state.x.log is False
    assert any("Z" in w for w in session.warnings)


def test_a_stroke_count_after_a_font_is_ignored():
    """set font duplex 2 — 2 was how often the pen retraced each line."""
    session = run("SET FONT DUPLEX 2\n")
    assert session.state.style.font == "serif"
    assert session.state.style.font_size is None
    assert session.warnings


# -- FIT the way the original spelled it --------------------------------
LINE = "SET ORDER X Y\n0 1\n1 3\n2 5\n3 7\n4 9\n"


def test_fit_order_is_the_degree():
    """fit poly order=1"""
    session = run(LINE + "FIT POLY ORDER=1 NODRAW\n")
    assert [round(v, 6) for _, v, _ in session.fits[0].parameters] == [1, 2]


def test_the_method_words_are_accepted():
    """fit poly order=1 curve nonlinear limited from 0.0 to 5.0e5"""
    session = run(LINE + "FIT POLY ORDER=1 NONLINEAR LIMITED FROM 0 TO 4 NODRAW\n")
    assert session.fits


def test_fit_curve_hands_the_curve_to_the_next_verb():
    """fit poly order=1 curve / join — the line gets JOIN's colour."""
    session = run(LINE + "FIT POLY ORDER=1 CURVE\nJOIN RED\n")
    assert len(session.frame.items) == 1
    curve = session.frame.items[0]
    assert isinstance(curve, Polyline)
    assert curve.color == "red"
    assert curve.y[0] == pytest.approx(1.0)
    assert curve.y[-1] == pytest.approx(9.0)


def test_fit_curve_leaves_the_declared_columns_alone():
    """The file re-reads its four-column data straight afterwards."""
    session = run(
        "SET ORDER X DX Y DY\n0 0.1 1 0.2\n1 0.1 3 0.2\n2 0.1 5 0.2\n"
        "FIT POLY ORDER=1 CURVE\nJOIN\n"
        "3 0.1 7 0.2\n4 0.1 9 0.2\nPLOT\n"
    )
    points = session.frame.items[-1]
    assert points.x == [3.0, 4.0]
    assert points.y == [7.0, 9.0]


def test_new_data_after_a_curve_wins():
    session = run(LINE + "FIT POLY ORDER=1 CURVE\n10 20\n11 22\nJOIN\n")
    assert session.frame.items[-1].x == [10.0, 11.0]


# -- continuation lines --------------------------------------------------
def test_a_backslash_continues_a_line():
    session = run("TITLE 1 2 \\\n   'split over two lines'\n")
    assert session.frame.items[-1].text == "split over two lines"


def test_a_continuation_reports_the_line_it_started_on():
    session = Session()
    session.run("SET ORDER X Y\nTITLE \\\n   SIDEWAYS 'x'\n", lenient=True)
    assert any("line 2" in s for s in session.skipped)


# -- an axis with nothing in it ------------------------------------------
def test_plot_axis_draws_a_frame_with_no_data():
    """plot axis — a second scale laid over a panel."""
    session = run("SET LIMITS X 0 10\nPLOT AXIS\n")
    assert session.frame.items == []
    assert session.frame.axis_only is True


def test_plot_axis_needs_no_data():
    Session().execute("PLOT AXIS")


def test_an_axis_only_frame_still_gets_a_page():
    from topdrawerx.display import layout

    session = run("SET LIMITS X 0 10\nPLOT AXIS\nNEW FRAME\n")
    assert len(layout(session.frames)) == 1


def test_placed_text_outside_the_frame_is_pointed_out():
    """The one difference from the original, made visible rather than silent."""
    session = run("SET LIMITS X 0 10\nSET LIMITS Y 0 10\nTITLE 940 850 'chi2 70.0'\n")
    assert any("inches on the paper" in w for w in session.warnings)


def test_text_inside_the_frame_says_nothing():
    session = run("SET LIMITS X 0 10\nSET LIMITS Y 0 10\nTITLE 5 5 'here'\n")
    assert not session.warnings


def test_page_text_is_never_stray():
    session = run("SET LIMITS X 0 10\nSET LIMITS Y 0 10\nTITLE 9.4 8.5 PAGE 'x'\n")
    assert not session.warnings


def test_automatic_limits_never_call_text_stray():
    """The limits are computed from the text, so it cannot fall outside them."""
    session = run(DATA + "PLOT\nTITLE 900 800 'x'\n")
    assert not any("inches on the paper" in w for w in session.warnings)
