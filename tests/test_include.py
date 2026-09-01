"""SET FILE INPUT / INCLUDE — reading one file from inside another."""

import pytest

from topdrawerx import Session
from topdrawerx.errors import TdxError


def session_in(tmp_path, **files: str) -> Session:
    """Write *files* into tmp_path and return a session rooted there."""
    for name, text in files.items():
        (tmp_path / name.replace("__", ".")).write_text(text, encoding="utf-8")
    return Session(base_dir=tmp_path)


# -- the ordinary case --------------------------------------------------
def test_data_comes_from_the_included_file(tmp_path):
    session = session_in(tmp_path, pts__dat="1 2\n2 4\n3 6\n")
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n")
    assert session.frame.items[-1].x == [1.0, 2.0, 3.0]


def test_include_is_the_same_thing(tmp_path):
    session = session_in(tmp_path, pts__dat="1 2\n2 4\n")
    session.run("SET ORDER X Y\nINCLUDE 'pts.dat'\nPLOT\n")
    assert len(session.frame.items[-1].x) == 2


def test_a_quoted_name_works_too(tmp_path):
    session = session_in(tmp_path, **{"lt__drift__dat": "1 2\n2 4\n"})
    session.run("SET ORDER X Y\nSET FILE INPUT 'lt.drift.dat'\nPLOT\n")
    assert len(session.frame.items[-1].x) == 2


def test_an_included_file_may_hold_commands(tmp_path):
    """The big legacy figures factor their furniture into a _frame.top."""
    session = session_in(
        tmp_path,
        frame__top="SET LIMITS X 0 10\nTITLE BOTTOM 'p (GeV/c)'\n",
    )
    session.run("SET FILE INPUT frame.top\n")
    assert session.state.x.limits() == (0.0, 10.0)
    assert session.state.titles["BOTTOM"] == "p (GeV/c)"


def test_the_including_line_stays_in_the_script(tmp_path):
    """The session refers to the data file; it does not swallow a copy of it."""
    session = session_in(tmp_path, pts__dat="1 2\n2 4\n")
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n")
    assert "SET FILE INPUT pts.dat" in session.script()
    assert "1 2" not in session.script()


def test_re_running_picks_up_an_edited_data_file(tmp_path):
    session = session_in(tmp_path, pts__dat="1 2\n2 4\n")
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n")
    (tmp_path / "pts.dat").write_text("1 2\n2 4\n3 6\n", encoding="utf-8")
    session.execute("SET LIMITS X 0 5")  # any command replays the log
    assert len(session.frame.items[-1].x) == 3


# -- resolution ---------------------------------------------------------
def test_names_resolve_beside_the_file_that_names_them(tmp_path, monkeypatch):
    """A figure directory is portable: run it from anywhere."""
    (tmp_path / "fig4").mkdir()
    (tmp_path / "fig4" / "pts.dat").write_text("1 2\n2 4\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    session = Session(base_dir=tmp_path / "fig4")
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n")
    assert len(session.frame.items[-1].x) == 2


def test_nesting_resolves_relative_to_the_inner_file(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "pts.dat").write_text("1 2\n2 4\n", encoding="utf-8")
    (tmp_path / "sub" / "inner.top").write_text("SET FILE INPUT pts.dat\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    session.run("SET ORDER X Y\nSET FILE INPUT sub/inner.top\nPLOT\n")
    assert len(session.frame.items[-1].x) == 2


def test_the_base_directory_is_restored_afterwards(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "inner.top").write_text("! nothing\n", encoding="utf-8")
    (tmp_path / "pts.dat").write_text("1 2\n2 4\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    session.run(
        "SET ORDER X Y\nSET FILE INPUT sub/inner.top\nSET FILE INPUT pts.dat\nPLOT\n"
    )
    assert len(session.frame.items[-1].x) == 2


# -- things that go wrong -----------------------------------------------
def test_a_missing_file_is_a_normal_error(tmp_path):
    session = Session(base_dir=tmp_path)
    with pytest.raises(TdxError) as excinfo:
        session.run("SET FILE INPUT nowhere.dat\n")
    assert "nowhere.dat" in str(excinfo.value)


def test_a_missing_file_is_skipped_by_a_lenient_run(tmp_path):
    session = Session(base_dir=tmp_path)
    session.run("SET FILE INPUT nowhere.dat\nTITLE TOP 'still here'\n", lenient=True)
    assert session.skipped
    assert session.state.titles["TOP"] == "still here"


def test_a_file_that_includes_itself_is_caught(tmp_path):
    (tmp_path / "loop.top").write_text("SET FILE INPUT loop.top\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    with pytest.raises(TdxError) as excinfo:
        session.run("SET FILE INPUT loop.top\n")
    assert "itself" in str(excinfo.value)


def test_a_two_file_cycle_is_caught(tmp_path):
    (tmp_path / "a.top").write_text("SET FILE INPUT b.top\n", encoding="utf-8")
    (tmp_path / "b.top").write_text("SET FILE INPUT a.top\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    with pytest.raises(TdxError):
        session.run("SET FILE INPUT a.top\n")


def test_an_error_inside_an_include_names_the_file(tmp_path):
    (tmp_path / "bad.top").write_text("TITLE TOP 'ok'\nSET LIMITS X 5 5\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    with pytest.raises(TdxError) as excinfo:
        session.run("SET FILE INPUT bad.top\n")
    assert "bad.top line 2" in str(excinfo.value)


def test_one_bad_line_inside_an_include_does_not_cost_the_file(tmp_path):
    """The whole point: a legacy data file with one odd line still plots."""
    (tmp_path / "pts.dat").write_text("1 2\nSET WOBBLE ON\n3 6\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n", lenient=True)
    assert session.frame.items[-1].x == [1.0, 3.0]
    assert any("pts.dat line 2" in w for w in session.warnings)


def test_leniency_survives_a_later_command(tmp_path):
    """A file loaded leniently must not be replayed strictly at the prompt."""
    (tmp_path / "pts.dat").write_text("1 2\nSET WOBBLE ON\n3 6\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    session.run("SET ORDER X Y\nSET FILE INPUT pts.dat\nPLOT\n", lenient=True)
    session.execute("SET SCALE Y LOG")  # replays the include
    assert session.state.y.log is True


def test_runaway_nesting_stops(tmp_path):
    """Distinct files, so the cycle guard does not catch it — the depth does."""
    for i in range(20):
        (tmp_path / f"f{i}.top").write_text(f"SET FILE INPUT f{i + 1}.top\n", encoding="utf-8")
    session = Session(base_dir=tmp_path)
    with pytest.raises(TdxError) as excinfo:
        session.run("SET FILE INPUT f0.top\n")
    assert "deep" in str(excinfo.value)


def test_other_set_file_forms_are_accepted_and_ignored(tmp_path):
    session = Session(base_dir=tmp_path)
    session.run("SET FILE OUTPUT plot.ps\n")
    assert any("SAVE" in w for w in session.warnings)


# -- the '(' comment ----------------------------------------------------
def test_a_leading_paren_comments_a_line_out():
    """Legacy files disable a block by putting '(' in front of every line."""
    session = Session()
    session.run("SET ORDER X Y\n1 2\n2 4\n(SET SCALE Y LOG\n(new\nPLOT\n")
    assert session.state.y.log is False
    assert session.frame.items[-1].x == [1.0, 2.0]
    assert session.skipped == []
