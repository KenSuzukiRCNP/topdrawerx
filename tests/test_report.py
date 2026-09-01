"""tdx --report: run old files and rank what they need."""

from topdrawerx import compat


def write(tmp_path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_a_clean_file_reports_no_trouble(tmp_path):
    path = write(tmp_path, "ok.top", "SET ORDER X Y\n1 2\n2 4\nPLOT\n")
    text = compat.run_report([path])
    assert "0 skipped" in text
    assert "what is missing" not in text


def test_the_ranking_puts_the_commonest_gap_first(tmp_path):
    path = write(
        tmp_path,
        "old.top",
        "DEFINE VALUE A=1\nDEFINE VALUE B=2\nSET WOBBLE ON\nSET ORDER X Y\n1 2\n2 4\nPLOT\n",
    )
    body = compat.run_report([path]).partition("most used first")[2]
    ranked = [l for l in body.splitlines() if l.startswith("      ")]
    assert "unknown command" in ranked[0]
    assert ranked[0].split()[0] == "2"


def test_files_that_draw_nothing_are_called_out(tmp_path):
    path = write(tmp_path, "empty.top", "SET LIMITS X 0 1\n")
    text = compat.run_report([path])
    assert "1 producing nothing" in text
    assert "nothing drawn" in text


def test_the_report_follows_includes(tmp_path):
    """The whole reason it runs the files instead of reading them."""
    write(tmp_path, "part.top", "SET WOBBLE ON\n")
    path = write(tmp_path, "main.top", "SET FILE INPUT part.top\nSET ORDER X Y\n1 2\n2 4\nPLOT\n")
    text = compat.run_report([path])
    assert "part.top line 1" in text


def test_a_gap_counts_the_same_inside_an_include(tmp_path):
    write(tmp_path, "part.top", "DEFINE VALUE A=1\n")
    path = write(tmp_path, "main.top", "DEFINE VALUE B=2\nSET FILE INPUT part.top\n")
    text = compat.run_report([path])
    assert "     2  unknown command <>" in text


def test_messages_that_differ_only_in_a_name_are_one_row():
    same = compat.reason_class("unknown title position 'RED'")
    assert same == compat.reason_class("unknown title position 'GREEN'")
    assert same == compat.reason_class("frame.top line 12: unknown title position 'BLUE'")


def test_an_apostrophe_is_not_a_quote():
    assert "don't" in compat.reason_class("FIT: don't understand 'order'")


def test_a_missing_file_is_reported_not_raised(tmp_path):
    text = compat.run_report([str(tmp_path / "gone.top")])
    assert "failed" in text
