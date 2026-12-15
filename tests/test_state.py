"""MapStartState.ini round trip and the MapStart memory helpers."""

from firestone_bot.state import HOLD_MAX_S, MapState


def test_roundtrip_utf16(tmp_path):
    p = tmp_path / "MapStartState.ini"
    p.write_text("[Memory]\nSessionStart=20260831005153\nClickedPoints=\n", encoding="utf-16")
    s = MapState.load(str(p))
    assert s.session_start == "20260831005153"
    assert not s.was_clicked(384, 1009)
    s.mark_clicked(384, 1009)
    assert p.read_bytes().startswith(b"\xff\xfe")
    s2 = MapState.load(str(p))
    assert s2.was_clicked(384, 1009) and s2.clicked_points == "|384|1009|"
    s2.reset()
    assert MapState.load(str(p)).clicked_points == ""


def test_missing_file(tmp_path):
    s = MapState.load(str(tmp_path / "nope.ini"))
    assert s.session_start == "" and s.clicked_points == ""


def test_held_points_outlive_the_reset_and_expire(tmp_path):
    """A point held after another screen opened there (the shop, 2026-12-15) is still held
    once the memory of clicks is cleared, until its time; near points are held with it."""
    p = tmp_path / "MapStartState.ini"
    p.write_text("[Memory]\nSessionStart=20261215120000\nClickedPoints=|1533|98|\n", "utf-16")
    s = MapState.load(str(p))
    s.hold("spot", 1533, 98, 6 * 3600, now=1000.0)
    s.hold("mission", 800, 500, 1800, now=1000.0)
    s.reset()
    s2 = MapState.load(str(p))
    assert s2.clicked_points == "" and p.read_bytes().startswith(b"\xff\xfe")
    assert s2.is_held("spot", 1533, 98, now=2000.0)
    assert s2.is_held("spot", 1533 + 8, 98 - 8, now=2000.0)  # an alignment a few px off
    assert not s2.is_held("spot", 1533 + 9, 98, now=2000.0)
    assert not s2.is_held("mission", 1533, 98, now=2000.0)  # another kind
    assert s2.held_until("mission", 800, 500, now=2000.0) == 2800
    assert not s2.is_held("mission", 800, 500, now=2800.0)  # its time is up
    assert s2.is_held("spot", 1533, 98, now=2800.0)
    s2.hold("spot", 300, 300, 60, now=30000.0)  # the ones whose time is up are dropped
    assert MapState.load(str(p)).held == "|spot|300|300|30060|"


def test_a_hold_made_while_the_clock_ran_ahead_is_dropped(tmp_path):
    """A hold ending further than the longest hold (HOLD_MAX_S) from now was made while the
    clock ran a day ahead (a date set back since): dropped, not stretched by the jump; no hold
    is longer than HOLD_MAX_S."""
    p = tmp_path / "MapStartState.ini"
    s = MapState.load(str(p))
    s.hold("mission", 800, 500, 1800, now=86400.0 + 1000.0)
    assert not s.is_held("mission", 800, 500, now=1060.0)
    assert s.held_until("mission", 800, 500, now=1060.0) is None
    s.hold("spot", 1533, 98, 30 * 3600, now=1060.0)
    assert MapState.load(str(p)).held == f"|spot|1533|98|{1060 + HOLD_MAX_S}|"


def test_held_points_in_a_utf8_file_with_other_sections(tmp_path):
    """The Python bot's own file (UTF-8 with a BOM) and a section it does not know: both
    kept when the held points are written."""
    p = tmp_path / "MapStartState.ini"
    p.write_text("[Memory]\nSessionStart=1\nClickedPoints=\n[Other]\nKey=Value\n", "utf-8-sig")
    s = MapState.load(str(p))
    s.hold("spot", 10, -20, 60, now=0.0)
    s2 = MapState.load(str(p))
    assert s2.is_held("spot", 10, -20, now=1.0) and s2.extra == {"Other": {"Key": "Value"}}


def test_unmark_forgets_one_click(tmp_path):
    s = MapState.load(str(tmp_path / "MapStartState.ini"))
    s.mark_clicked(1, 2)
    s.mark_clicked(3, 4)
    s.unmark(1, 2)
    assert not s.was_clicked(1, 2) and s.was_clicked(3, 4)
