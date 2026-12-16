"""The map section's popups when the screen changes under the bot's reads (tests/screens.py's
scenes on the virtual clock): a price drawn a frame late or gone after the first read, a popup
that never settles, a panel missing from a read, a popup that opens late; and popups the
reader cannot see (another interface style, or the reader blinded), told by the centre's look
(map_close.look / changed) and closed beside where any popup draws, never clicked through;
from the labels and from the fixed list (a map drawn too small for its labels). And a search
beyond the edge cut short by the Stop, the mouse guard or the game leaving the front."""

from __future__ import annotations

import re

import numpy as np
import pytest

from firestone_bot.features import map_align, map_detect, map_redeem, map_start
from firestone_bot.game import BotStopped, Game, GameNotInFront, StepAborted
from firestone_bot.inputguard import UserInterrupted
from firestone_bot.vision import atlas, mission_popup
from tests import screens

UNREAD_LINE = "Map: {} opened something the bot cannot read; closing it"
CLICK_AT = r"the mission click at (the listed point )?\(\d+, \d+\)( \(map moved (down|up)\))?"
UNREAD_STUCK = (
    "Map: what opened stays open (two close taps, or nowhere safe to tap); map section stopped"
)
POINTS = [(800, 500), (1100, 600), (600, 700)]  # the labels found (map_detect), logical


def _game(monkeypatch, tmp_path, scene, name, **settings):
    folder = tmp_path / name
    folder.mkdir(exist_ok=True)
    settings.setdefault("Timing", "safe")
    return screens.scene_game(monkeypatch, scene, folder, **settings)


def _detect(monkeypatch, scene, points=POINTS):
    monkeypatch.setattr(
        map_detect, "find_missions", lambda g: list(points) if scene.map_offset == 0 else []
    )
    monkeypatch.setattr(map_align, "align_map", lambda g: None)


SQUADS = atlas.MAP_MISSION_GROUPS["2 Squad"]  # the first category's 22 points: a quicker visit


def _fixed_list(monkeypatch, points=None):
    """The fallback's fixed list on the bench's reference-size popups (the switch's threshold
    raised over every scale, as on a map drawn too small for its labels), `points` in place
    of the 78; no alignment."""
    monkeypatch.setattr(map_start, "DETECT_MIN_SCALE", 2.0)
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    if points is not None:
        monkeypatch.setattr(map_start, "_listed_points", lambda: list(points))


def _closed_beside(scene, popup, times=1):
    """`popup` opened `times` and each time closed by one tap beside its panel, nothing else
    clicked while it was open."""
    clicks = scene.clicks_on(popup)
    assert len(clicks) == times, scene.events
    assert not any(scene.panel(popup).contains(x, y) for x, y in clicks)


# --- a price drawn late, a price gone, a popup that never settles --------------------------
@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("shape", [(1920, 1009, "centre"), (1600, 1200, "top")])
def test_a_price_drawn_after_the_first_read_is_seen(monkeypatch, tmp_path, shape, timing):
    """The free layout's orange gets its gem 50 ms after the bot's first read of it, before
    the second (gems.CONFIRM_MS later): the reads disagree, the next two agree on the gem,
    and the Speed up is a price (pressed, it would be the paid button)."""
    s = screens.Morph(*shape, morphs={"free": "free-gem"})
    s.list_queue = ["free"]
    g = _game(monkeypatch, tmp_path, s, "late-gem", Timing=timing)
    assert map_redeem._checks(g) is True
    assert s.switched and s.switched[0] >= 2  # the first reads saw no price
    assert s.speed_ups == 0 and s.faults == []
    assert s.popup is None and s.closed_x == 1 and s.clicks_on("free") == []
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines


def test_a_price_seen_once_counts(monkeypatch, tmp_path):
    """A gem in the first read only (the popup turns free under the bot's eyes): a gem seen
    in any read counts, as in gems.shows_gem; closed by its X, the Free never pressed."""
    s = screens.Morph(1920, 1009, morphs={"free-gem": "free"})
    s.list_queue = ["free-gem"]
    g = _game(monkeypatch, tmp_path, s, "gem-once")
    assert map_redeem._checks(g) is True
    assert s.switched and s.switched[0] >= 2  # the later reads saw no price
    assert s.speed_ups == 0 and s.faults == [] and s.closed_x == 1
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines


def test_reads_that_never_agree_are_an_unknown_popup(monkeypatch, tmp_path):
    """The free popup 30 px higher at every other read: never two reads alike, so whatever
    the reads said it is unknown: closed by its X, the Free never pressed."""
    s = screens.Flicker(1920, 1009)
    s.list_queue = ["free"]
    g = _game(monkeypatch, tmp_path, s, "flicker")
    assert map_redeem._checks(g) is True
    assert s.speed_ups == 0 and s.faults == [] and s.closed_x == 1
    assert g.diagnostics == ["mission-dialog-unknown.png"]


def test_a_gem_in_reads_that_never_agree_after_a_speed_up_is_a_gem_met(monkeypatch, tmp_path):
    """After the free speed-up, a window that never settles and shows a gem in some reads
    only (the last one without): an unknown popup, but a gem seen counts: never confirmed,
    a gem met, closed by its X."""
    s = screens.Flicker(1920, 1009, pair=("free-gem", "free-up"))
    s.list_queue, s.after_free = ["free"], "free-gem"
    g = _game(monkeypatch, tmp_path, s, "flicker-gem")
    assert map_redeem._checks(g) is True
    assert s.speed_ups == 1 and s.faults == [] and s.closed_x == 1
    assert g.vars[map_redeem.GEM_SEEN] == 1 and "mission-gem-dialog.png" in g.diagnostics


@pytest.mark.parametrize(("gap", "timing"), [(1, "safe"), (2, "safe"), (1, "fast"), (2, "fast")])
def test_a_panel_missing_from_a_read_is_not_gone(monkeypatch, tmp_path, gap, timing):
    """A Start that takes no press, and the panel missing from the next one or two reads (a
    re-layout): gone needs two reads without a panel and the centre as before the click; the
    popup is closed by its X and the mission not counted."""
    s = screens.Gap(1920, 1009, gap=gap)
    s.queue, s.idle = ["start-deaf"], 4
    _detect(monkeypatch, s, POINTS[:1])
    g = _game(monkeypatch, tmp_path, s, "gap", Timing=timing)
    assert map_start.map_start(g) is True
    assert s.started == 0 and s.faults == [] and s.closed_x == 1
    assert "Mission Start: the popup stayed open after Start; closed" in g.lines
    assert not any("mission(s) started" in line for line in g.lines)


# --- a popup that opens late ----------------------------------------------------------------
@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("delay", [1.2, 1.6, 2.5])
def test_a_start_popup_that_opens_late_is_started(monkeypatch, tmp_path, delay, timing):
    """A game that hitches (every click on a mission's label): each popup shows 1.2 to 2.5 s
    after its click. It is started before the next click, none closed, no click made while
    one is coming."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.queue, s.idle = ["start"] * 3, 6
    _detect(monkeypatch, s)
    g = _game(monkeypatch, tmp_path, s, "late", Timing=timing)
    assert map_start.map_start(g) is True
    assert s.started == 3 and s.closed_x == s.closed_out == 0, g.lines
    assert s.early == [] and s.faults == []


@pytest.mark.parametrize("looks", [["start"] * 3, ["start+rb", "paid+rb", "start+rb"]])
def test_a_popup_later_than_the_wait_is_found_before_the_next_click(monkeypatch, tmp_path, looks):
    """Safe timing, popups 3.5 s after their click (past the 3 s waited for): found by the
    look before the next click, the last one before the pass ends and the map is dragged
    (the drag drops that look); started, or of another style closed beside; nothing clicked
    on them."""
    s = screens.LateScene(1920, 1009, delay=3.5)
    s.queue, s.idle = list(looks), 6
    _detect(monkeypatch, s)
    g = _game(monkeypatch, tmp_path, s, "later")
    assert map_start.map_start(g) is True
    assert s.early == [] and s.faults == []
    if looks[0] == "start":
        assert s.started == 3 and s.closed_x == s.closed_out == 0
    else:
        assert s.started == 0 and s.closed_out == 3


def test_the_look_before_a_click_is_dropped_when_the_map_moves(monkeypatch, tmp_path):
    """Missions found with the map in place and moved up: the look before the last click (on
    the moved map) is no reference once the map is dragged back; kept, the next search would
    take the map's move for something open and tap beside it on the map."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start", "start"], 6
    scroll = atlas.MAP_DETECT_SCROLL
    found = {0: [(800, 500)], -scroll: [(600, 700 - scroll)]}
    monkeypatch.setattr(map_detect, "find_missions", lambda g: list(found.get(s.map_offset, [])))
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    g = _game(monkeypatch, tmp_path, s, "moved")
    assert map_start.map_start(g) is True
    assert s.started == 2 and s.faults == [] and s.closed_out == 0
    assert not any("cannot read" in line for line in g.lines)


@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("delay", [1.2, 2.5])
def test_a_start_popup_that_opens_late_is_started_from_the_fixed_list(
    monkeypatch, tmp_path, delay, timing
):
    """The fixed list, the same hitch: every popup is started, none closed, nothing clicked
    on an open popup (the next point is clicked while it is still coming: see below)."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.queue, s.idle = ["start"] * 3, 6
    _fixed_list(monkeypatch)
    g = _game(monkeypatch, tmp_path, s, "late-xy", Timing=timing)
    assert map_start.map_start(g) is True
    assert s.started == 3 and s.closed_x == s.closed_out == 0 and s.faults == []


NORTH_FIRST = [(1300, 26), (384, 1009), (484, 920)]  # a north-edge point, then two others


def test_a_start_popup_that_opens_while_the_map_is_dragged_back_is_started(monkeypatch, tmp_path):
    """The fixed list, a north-edge point (the map dragged down for it, then back): its popup
    shows 1.2 s after the click, during the drag back; found before the next click and
    started, nothing clicked on it."""
    s = screens.LateScene(1920, 1009, delay=1.2)
    s.queue, s.idle = ["start", "start"], 4
    _fixed_list(monkeypatch, NORTH_FIRST)
    g = _game(monkeypatch, tmp_path, s, "north")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 2 and s.closed_x == s.closed_out == 0


def test_a_popup_the_reader_cannot_see_opening_while_the_map_is_dragged_back(monkeypatch, tmp_path):
    """A north-edge point's drag back drops its look before the click (the map moved): a
    late popup is waited for before it, so one the reader cannot see, showing 1.2 s after
    the click, is closed beside it and the next point is not clicked on it."""
    s = screens.LateScene(1920, 1009, delay=1.2)
    s.queue, s.idle = ["start+rb", "start"], 4
    _fixed_list(monkeypatch, NORTH_FIRST)
    g = _game(monkeypatch, tmp_path, s, "north-rb")
    assert map_start.map_start(g) is True
    assert s.faults == []


@pytest.mark.parametrize("look", ["start", "start+rb"])
def test_a_late_popup_showing_during_a_north_points_drag(monkeypatch, tmp_path, look):
    """The fixed list: the drag before a north-edge point drops the look before the last
    click, so a popup that click opened late is waited for before the drag (and one that
    shows during the drag is read before the north click): never clicked on."""
    s = screens.LateScene(1920, 1009, delay=1.2)
    s.queue, s.idle = [look, "start"], 4
    _fixed_list(monkeypatch, [(384, 1009), *NORTH_FIRST])
    g = _game(monkeypatch, tmp_path, s, "north-second")
    map_start.map_start(g)
    assert s.faults == []


@pytest.mark.xfail(
    strict=True,
    reason="the fixed list clicks the next point 1.0 s after a click that showed nothing (the "
    "AHK timing): waiting 2.5 s for a late popup would cost 1.5 s on every point without a "
    "mission, up to 2 x 78 points a visit; the late popup is started after that click",
)
@pytest.mark.parametrize("delay", [1.2, 2.5])
def test_the_fixed_list_waits_for_a_late_popup(monkeypatch, tmp_path, delay):
    s = screens.LateScene(1920, 1009, delay=delay)
    s.queue, s.idle = ["start"] * 3, 6
    _fixed_list(monkeypatch)
    g = _game(monkeypatch, tmp_path, s, "late-xy-wait", Timing="fast")
    assert map_start.map_start(g) is True
    assert s.early == []


@pytest.mark.parametrize("look", ["start", "start+rb"])
def test_a_late_popup_on_the_map_moved_beyond_its_edge(monkeypatch, tmp_path, look):
    """A mission found only once the map is dragged down (north revealed: Doomfire Island,
    logical (1300, 26) in place), its popup showing 1.2 s after the click, of the known style
    or not: handled (started, or closed beside it) before the map is dragged back, never
    dragged or clicked under, and the map back in place."""
    s = screens.LateScene(1920, 1009, delay=1.2)
    s.queue, s.idle = [look, "start"], 4
    scroll = atlas.MAP_DETECT_SCROLL
    found = {scroll: [(1300, 26 + scroll)]}
    monkeypatch.setattr(map_detect, "find_missions", lambda g: list(found.get(s.map_offset, [])))
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    g = _game(monkeypatch, tmp_path, s, "edge-" + look)
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.early == [] and s.map_offset == 0
    assert all(popup is None for src, _x, _y, popup in s.events if src == "drag"), s.events
    if look == "start":
        assert s.started == 2 and s.closed_x == s.closed_out == 0
    else:
        assert s.started == 1
        _closed_beside(s, "start+rb")


# --- popups the reader cannot see ---------------------------------------------------------
@pytest.mark.parametrize("way", ["labels", "points"])
def test_a_mission_popup_of_another_style_is_closed_beside_it(monkeypatch, tmp_path, way):
    """A map click opens a popup the reader cannot see (red and blue swapped: another
    interface style): the centre changed, so it is closed beside where any popup draws,
    captured once, and no map point is clicked through it."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start+rb", "paid+rb"], 4
    _detect(monkeypatch, s, POINTS[:2])
    if way == "points":
        _fixed_list(monkeypatch, SQUADS)
    g = _game(monkeypatch, tmp_path, s, "rb-" + way)
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 0 and s.closed_out == 2
    _closed_beside(s, "start+rb")
    _closed_beside(s, "paid+rb")
    # the click named by its point (and the pass, the fixed list's by its listed point)
    said = [m for m in g.lines if re.fullmatch(UNREAD_LINE.format(CLICK_AT), m)]
    assert len(said) == 2, g.lines
    assert g.diagnostics.count("mission-popup-unread.png") == 1


@pytest.fixture
def blind(monkeypatch):
    """The reader blinded: its panel colour matches nothing (a colour shift past its margins,
    a style it was never measured on); everything else on screen as it is."""
    monkeypatch.setattr(mission_popup, "cream_mask", lambda img: np.zeros(img.shape[:2], bool))


@pytest.mark.parametrize("way", ["labels", "points"])
@pytest.mark.parametrize(
    "shape", [(1920, 1009, "centre"), (1280, 1024, "top"), (3440, 1440, "centre")]
)
def test_with_the_reader_blind_the_popups_are_closed_beside_them(
    monkeypatch, tmp_path, blind, shape, way
):
    """Every popup a map click opens, unread: closed beside it, nothing of it pressed (its
    Complete instantly, Speed up and Cancel lie over missions and where fixed points fall)."""
    s = screens.Scene(*shape)
    s.queue, s.idle = ["start", "paid", "free"], 4
    _detect(monkeypatch, s)
    if way == "points":
        _fixed_list(monkeypatch, SQUADS)
    g = _game(monkeypatch, tmp_path, s, "blind-" + way)
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == s.speed_ups == 0 and s.closed_out == 3
    for popup in ("start", "paid", "free"):
        _closed_beside(s, popup)


def test_the_list_tap_opens_what_the_reader_cannot_see(monkeypatch, tmp_path, blind):
    """The list's in-progress popup, unread: closed beside it, and the visit goes to the
    troops (never the paid Speed up or the Cancel)."""
    s = screens.Scene(1920, 1009)
    s.list_queue = ["paid"]
    g = _game(monkeypatch, tmp_path, s, "blind-list")
    assert map_redeem._checks(g) is True
    assert s.faults == [] and s.speed_ups == 0
    _closed_beside(s, "paid")
    assert UNREAD_LINE.format("the tap on the mission list") in g.lines
    assert g.diagnostics == ["mission-popup-unread.png"]


def test_a_window_the_reader_cannot_see_after_a_speed_up_is_a_gem_met(monkeypatch, tmp_path):
    """The free speed-up pressed, then a window of another style: never confirmed, counted as
    a gem met (twice in a row: free speed-ups off), closed beside it, Goto Troops."""
    s = screens.Scene(1920, 1009)
    s.list_queue, s.after_free = ["free", "free"], "rewards+rb"
    g = _game(monkeypatch, tmp_path, s, "rb-after-free")
    assert map_redeem._checks(g) is True
    assert s.speed_ups == 1 and s.claimed == 0 and s.faults == []
    _closed_beside(s, "rewards+rb")
    assert g.vars[map_redeem.GEM_SEEN] == 1 and "mission-gem-dialog.png" in g.diagnostics
    what = "a window the bot cannot read opened after a speed-up click"
    assert f"Mission Check: {what}: not confirmed" in g.lines
    assert UNREAD_LINE.format("the speed-up click") in g.lines


@pytest.mark.parametrize(("delay", "timing"), [(0.0, "safe"), (1.5, "safe"), (1.5, "fast")])
def test_a_window_the_reader_cannot_see_after_a_claim_is_closed_first(
    monkeypatch, tmp_path, delay, timing
):
    """A window of another style that opens after the Mission Rewards' Okay (a level-up):
    at once, the Okay's own check sees the centre still changed and closes it beside; once
    they are gone, the next check sees the centre changed since its tap on the list and
    closes it beside (and says so), before the next tap on the list."""
    s = screens.AfterOkay(1920, 1009, then="paid+rb", delay=delay)
    s.list_queue = ["rewards", "paid"]
    g = _game(monkeypatch, tmp_path, s, "after-okay", Timing=timing)
    assert map_redeem._checks(g) is True
    assert s.claimed == 1 and s.faults == [] and s.closed_x == 1
    _closed_beside(s, "paid+rb")
    said = UNREAD_LINE.format("something since the last map click") in g.lines
    assert said == (delay > 0)


@pytest.mark.parametrize("way", ["labels", "points"])
def test_a_popup_the_reader_cannot_see_that_opens_late(monkeypatch, tmp_path, way):
    """The hitch and the other style together: closed beside it once it shows, before any
    map click lands on it."""
    s = screens.LateScene(1920, 1009, delay=1.6)
    s.queue, s.idle = ["paid+rb", "start+rb"], 4
    _detect(monkeypatch, s, POINTS[:2])
    if way == "points":
        _fixed_list(monkeypatch, SQUADS)
    g = _game(monkeypatch, tmp_path, s, "rb-late-" + way)
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 0 and s.closed_out == 2
    _closed_beside(s, "paid+rb")
    _closed_beside(s, "start+rb")


@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("delay", [1.5, 1.8, 2.0, 2.3, 2.6, 2.95])
def test_what_the_list_tap_opens_late_is_closed_before_the_first_map_click(
    monkeypatch, tmp_path, timing, delay
):
    """The list tap's popup, of another style, shows after the reads of the check: the
    look before that tap goes with the visit to the troops (map_redeem's Watch), so the
    change is seen before the map is searched and clicked, and closed beside, never clicked
    through (the hitch delays the mission's popup too). Up to LATE_MS late: in fast timing
    the first map click came 1.7 s after the list tap, under a popup more than 1.7 s late
    (review of the 89H9TQ fix, 2026-12-16): that tap is waited out first."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.list_queue, s.queue, s.idle = ["paid+rb"], ["start"], 2
    _detect(monkeypatch, s, POINTS[:1])
    g = _game(monkeypatch, tmp_path, s, "rb-late-list", Timing=timing)
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events] == ["list", "screen", "map", "screen", "close"]
    assert s.faults == [] and s.early == [] and s.started == 1
    _closed_beside(s, "paid+rb")
    assert UNREAD_LINE.format("something since the last map click") in g.lines


def test_a_panel_with_nowhere_to_tap_beside_it_stops_the_visit(monkeypatch, tmp_path):
    """A cream panel almost as wide as the client and no X (here at 16:9): no point beside
    it on the client, so nothing is tapped (another window could take it), it is said and
    captured, and map_redeem raises StepAborted."""
    box = screens.centred_box(0.93, 1.8)
    monkeypatch.setitem(
        screens.LOOKS, "cream-wide", screens.Look((), box, edits=((box, screens.CREAM),))
    )
    s = screens.Scene(1920, 1080)
    s.list_queue, s.queue, s.idle = ["cream-wide"], ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "wide")
    with pytest.raises(StepAborted, match=map_redeem.STUCK):
        map_redeem.map_redeem(g)
    assert [e[0] for e in s.events] == ["list"] and s.faults == []
    assert g.diagnostics == ["mission-dialog-unknown.png", "mission-popup-stuck.png"]


@pytest.mark.parametrize("way", ["labels", "points"])
def test_what_a_map_click_opens_unread_and_stuck_stops_the_search(monkeypatch, tmp_path, way):
    """A map click opens a popup of another style that the taps beside it do not close:
    said, captured, and nothing more is clicked on the map."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle, s.stuck = ["start+rb", "start"], 4, True
    _detect(monkeypatch, s, POINTS[:2])
    if way == "points":
        _fixed_list(monkeypatch)
    g = _game(monkeypatch, tmp_path, s, "rb-stuck-map-" + way)
    assert map_start.map_start(g) is False
    assert [e[0] for e in s.events] == ["map", "screen", "screen"] and s.faults == []
    assert UNREAD_STUCK in g.lines and "mission-popup-stuck.png" in g.diagnostics


def test_what_the_reader_cannot_see_and_does_not_close_stops_the_visit(monkeypatch, tmp_path):
    """Unread after the list tap and still there after two taps beside it: said, captured,
    and map_redeem raises StepAborted (the runner goes back to the main screen): no mission
    started under it, no campaign."""
    s = screens.Scene(1920, 1009)
    s.list_queue, s.stuck, s.queue, s.idle = ["paid+rb"], True, ["start"], 4
    claimed = []
    monkeypatch.setattr(map_redeem, "claim_campaign", lambda g: claimed.append(1))
    g = _game(monkeypatch, tmp_path, s, "rb-stuck", Campaign="1")
    with pytest.raises(StepAborted, match=map_redeem.STUCK):
        map_redeem.map_redeem(g)
    assert [e[0] for e in s.events] == ["list", "screen", "screen"]
    assert not any(s.panel("paid+rb").contains(x, y) for x, y in s.clicks_on("paid+rb"))
    assert UNREAD_STUCK in g.lines and "mission-popup-stuck.png" in g.diagnostics
    assert s.faults == [] and s.started == 0 and claimed == []


# --- the guards of the second review's follow-ups (third review, 2026-10-31) -------------
TRADE_THEN_NORTH = [(1255, 853), (1533, 98), (1608, 119)]


@pytest.mark.parametrize("look", ["start", "paid"])
def test_a_popup_shown_during_the_north_drag_is_handled_and_the_map_put_back(
    monkeypatch, tmp_path, look
):
    """The fixed list: Trade Route's popup shows 3.4 s after its click, after the wait
    before the north drag, during the drag. Read before the north click and handled
    (started, or closed by its X), the map dragged back, the north point left for the second
    round."""
    s = screens.LateScene(1920, 1009, delay=3.4)
    s.queue, s.idle = [look, "start"], 6
    _fixed_list(monkeypatch, TRADE_THEN_NORTH)
    g = _game(monkeypatch, tmp_path, s, "north-drag-" + look, Timing="fast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.map_offset == 0
    assert [e[0] for e in s.events][:4] == ["map", "drag", "screen", "drag"], s.events


@pytest.mark.parametrize("delay", [1.8, 2.3, 2.6, 2.95])
@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_a_list_popup_shown_after_the_checks_is_closed_before_the_campaign(
    monkeypatch, tmp_path, timing, delay
):
    """No idle troops (the owner's usual visit) and the list tap's popup up to LATE_MS late,
    after the checks' reads: closed by its X before the campaign icon is tapped, none on its
    way then (the wait before the end is the campaign's too: review of the 89H9TQ fix)."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.list_queue, s.idle = ["paid"], 0
    seen = []

    def claim(g):
        s.tick()
        seen.append((s.popup, s.pending))

    monkeypatch.setattr(map_redeem, "claim_campaign", claim)
    g = _game(monkeypatch, tmp_path, s, "late-campaign", Timing=timing, Campaign="1")
    map_redeem.map_redeem(g)
    assert seen == [(None, None)] and s.closed_x == 1 and s.faults == [] and s.early == []
    assert s.map_closed == 0  # the campaign's claim leaves the map (its own BigClose)


@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_the_end_waits_only_for_a_list_tap_that_showed_nothing(monkeypatch, tmp_path, timing):
    """A list tap that showed a popup (every visit of report 89H9TQ: a mission in progress)
    leaves nothing to wait for at the end; one that showed nothing is waited out until
    LATE_MS after its click, no longer: counted from the click, as map_start counts its own
    (reviews of the 89H9TQ fix, 2026-12-16: counted from the tap's return, after its settle,
    it ended 1 s later). In safe timing the end comes after LATE_MS: nothing is waited."""
    waits = []
    real = map_redeem._wait_listed

    def wait(g, watch):
        start = g.now()
        real(g, watch)
        waits.append((watch.listed, start, g.now()))

    monkeypatch.setattr(map_redeem, "_wait_listed", wait)
    s = screens.Scene(1920, 1009)
    s.list_queue, s.idle = ["paid"], 0
    g = _game(monkeypatch, tmp_path, s, f"no-wait-{timing}", Timing=timing)
    map_redeem.map_redeem(g)
    assert [(listed, round(end - start, 3)) for listed, start, end in waits] == [(None, 0.0)]
    waits.clear()
    s = screens.Scene(1920, 1009)
    s.idle = 0  # the list tap shows nothing
    g = _game(monkeypatch, tmp_path, s, f"wait-{timing}", Timing=timing)
    clicks = []
    press = s.press

    def pressed(x, y):
        if s.source == "list":
            clicks.append(s.now())
        press(x, y)

    s.press = pressed
    map_redeem.map_redeem(g)
    ((listed, start, end),) = waits
    (click,) = clicks
    assert listed == pytest.approx(click, abs=0.001) and s.map_closed == 1
    late = map_start.LATE_MS / 1000
    assert end - click == pytest.approx(max(late, start - click), abs=0.001)


@pytest.mark.parametrize("delay", [1.8, 2.3, 2.6, 2.95])
@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_a_list_popup_shown_after_the_checks_is_closed_before_the_map_is_left(
    monkeypatch, tmp_path, timing, delay
):
    """The same with the campaign switch off: the popup closed by its X, then the map by
    its own, nothing else tapped (report 89H9TQ: the map stayed open under the heroes'
    upgrade). Up to LATE_MS late: in fast timing the end read 2.2 s after the tap and its X's
    tap was taken by a popup later than that (review of that fix); the tap is waited out."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.list_queue, s.idle = ["paid"], 0
    g = _game(monkeypatch, tmp_path, s, "late-leave", Timing=timing)
    map_redeem.map_redeem(g)
    assert s.closed_x == 1 and s.map_closed == 1 and s.faults == [] and s.early == []
    assert [e[0] for e in s.events][-1] == "close"


@pytest.mark.parametrize(("w", "h", "placement"), screens.cases())
def test_the_map_is_left_by_its_x_at_every_shape(monkeypatch, tmp_path, w, h, placement):
    """The campaign switch off, nothing on the map: the visit ends on the map's own X, read
    by its look at the window's corner (the bench draws it there, as the game does: review
    of the 89H9TQ fix), then nothing more once the main screen shows."""
    s = screens.Scene(w, h, placement, corner_x=True)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"leave-{w}x{h}-{placement}")
    map_redeem.map_redeem(g)
    assert s.map_closed == 1 and s.faults == [], (s.faults, s.events)
    closes = [e for e in s.events if e[0] == "close"]
    assert len(closes) == 1 and s.map_x.contains(closes[0][1], closes[0][2])


class LostClose(screens.Scene):
    """A game that hitches: the first `lost` taps on the map's X are taken by nothing."""

    def __init__(self, *a, lost: int = 1, **k):
        super().__init__(*a, **k)
        self.lost = lost

    def press(self, x: int, y: int) -> None:
        if self.source == "close" and self.lost and not self.on_main:
            self.tick()
            self.events.append(("close", x, y, self.popup))
            self.lost -= 1
            return
        super().press(x, y)


def test_a_tap_on_the_map_x_that_is_lost_is_made_again(monkeypatch, tmp_path):
    s = LostClose(1920, 1009, lost=1)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, "lost-close", Timing="fast")
    map_redeem.map_redeem(g)
    assert s.map_closed == 1 and s.faults == []
    assert [e[0] for e in s.events].count("close") == 2


@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_a_map_x_that_stays_stops_the_map_section(monkeypatch, tmp_path, timing):
    """Two taps on the map's X and it is still there: the visit ends (the runner's recovery
    goes back to the main screen), not a third blind tap. Each tap is read again until
    LATE_MS after its click, no longer: the second tap comes LATE_MS and a hover after the
    first, the stop LATE_MS after the second (third review of the 89H9TQ fix, 2026-12-16)."""
    s = LostClose(1920, 1009, lost=5)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"stuck-close-{timing}", Timing=timing)
    closes = []
    press = s.press

    def pressed(x, y):
        if s.source == "close":
            closes.append(s.now())
        press(x, y)

    s.press = pressed
    with pytest.raises(StepAborted, match=map_redeem.X_STAYS):
        map_redeem.map_redeem(g)
    stopped = s.now()
    assert [e[0] for e in s.events].count("close") == 2 and s.faults == []
    assert "Map: the map's X stays after two taps; map section stopped" in g.lines
    hover = (Game.HOVER_FAST_MS if timing == "fast" else Game.HOVER_SAFE_MS) / 1000
    late = map_start.LATE_MS / 1000
    first, second = closes
    assert second - first == pytest.approx(late + hover, abs=0.01)
    assert stopped - second == pytest.approx(late, abs=0.01)


class HoverX(LostClose):
    """The map's X unread while the pointer is on it: a hovered button is drawn lighter (here
    white, the bench's stand-in for an X neither reader reads); the first `lost` taps on it
    taken by nothing."""

    def lit(self) -> bool:
        """Whether the X is drawn lit now: the pointer on it."""
        return self.map_x.contains(*self.pointer)

    def client_image(self, popup):
        img = super().client_image(popup)
        if self.on_main or popup is not None or not self.lit():
            return img
        b, c = self.map_x, self.client
        x1, y1 = max(0, int(b.x1) - c.x), max(0, int(b.y1) - c.y)
        img = img.copy()
        img[y1 : int(b.y2 + 1) - c.y, x1 : int(b.x2 + 1) - c.x] = 255
        return img


class FadeX(HoverX):
    """HoverX whose X stays lit `fade` s after the pointer leaves it: a hover's light fades,
    it does not go at once."""

    def __init__(self, *a, fade: float = 0.2, **k):
        self.left: float | None = None  # when the pointer last left the X (virtual time)
        super().__init__(*a, **k)
        self.fade = fade

    @property
    def pointer(self) -> tuple[int, int]:
        return self._at

    @pointer.setter
    def pointer(self, p: tuple[int, int]) -> None:
        at = getattr(self, "_at", None)
        if at is not None and self.map_x.contains(*at) and not self.map_x.contains(*p):
            self.left = self.now()
        self._at = p

    def lit(self) -> bool:
        return super().lit() or (self.left is not None and self.now() < self.left + self.fade)


def _on_x(s: screens.Scene) -> tuple[int, int]:
    """The map's X's centre, screen px."""
    b = s.map_x
    return round((b.x1 + b.x2) / 2), round((b.y1 + b.y2) / 2)


@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_the_map_x_is_read_with_the_pointer_off_it(monkeypatch, tmp_path, timing):
    """A hovered button is drawn lighter, the map's X too: read under the pointer, a lost
    tap on it would read as the map gone and the visit end with the map open (report
    89H9TQ's problem), and a pointer left on its spot by an earlier tap (a screen closed by
    its own X there) as no map at all. The X is read with the pointer parked on open sea
    (third review of the 89H9TQ fix, 2026-12-16)."""
    s = HoverX(1920, 1009, lost=1)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"hover-{timing}", Timing=timing)
    g.refresh_window()
    g.move_screen(*_on_x(s))
    assert not map_redeem._map_x(g)  # the bench: unread under the pointer
    g.move_to(map_redeem.LEAVE_PARK)
    assert map_redeem._map_x(g)
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events].count("close") == 2  # the lost tap made again
    assert s.map_closed == 1 and s.faults == []
    s = HoverX(1920, 1009, lost=0)
    g = _game(monkeypatch, tmp_path, s, f"hover-first-{timing}", Timing=timing)
    g.refresh_window()
    g.move_screen(*_on_x(s))  # the pointer on the X's spot when the visit ends
    map_redeem._leave_map(g)
    assert s.map_closed == 1 and s.faults == []
    assert not any("not open" in line for line in g.lines)
    s = HoverX(1920, 1009, lost=2)  # the second tap lost too: read off the X as well
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"hover-stays-{timing}", Timing=timing)
    with pytest.raises(StepAborted, match=map_redeem.X_STAYS):
        map_redeem.map_redeem(g)
    assert [e[0] for e in s.events].count("close") == 2 and s.faults == []


@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_the_map_x_is_read_once_its_hover_light_faded(monkeypatch, tmp_path, timing):
    """A hover's light fades in a moment, it does not go at once: read right after the
    pointer left it, the X would still be unread. The park waits PARK_MS (the X unread here
    0.2 s after the pointer left it), at the first read as after a lost tap (third review of
    the 89H9TQ fix, 2026-12-16)."""
    s = FadeX(1920, 1009, lost=1)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"fade-{timing}", Timing=timing)
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events].count("close") == 2
    assert s.map_closed == 1 and s.faults == []
    s = FadeX(1920, 1009, lost=0)
    g = _game(monkeypatch, tmp_path, s, f"fade-first-{timing}", Timing=timing)
    g.refresh_window()
    g.move_screen(*_on_x(s))
    map_redeem._leave_map(g)
    assert s.map_closed == 1 and s.faults == []
    assert not any("not open" in line for line in g.lines)


class SlowClose(screens.Scene):
    """The first tap on the map's X closes the map `delay` s later: taken late in a hitch,
    not lost."""

    def __init__(self, *a, delay: float = 2.0, **k):
        super().__init__(*a, **k)
        self.delay = delay
        self.due: float | None = None

    def tick(self):
        super().tick()
        if self.due is not None and self.now() >= self.due:
            self.due = None
            self.map_closed += 1
            self.on_main = True

    def press(self, x, y):
        self.tick()
        if (
            self.source == "close"
            and not self.map_closed
            and self.due is None
            and self.popup is None
            and self.map_x.contains(x, y)
        ):
            self.events.append(("close", x, y, None))
            self.due = self.now() + self.delay
            return
        super().press(x, y)


@pytest.mark.parametrize("delay", [1.0, 1.6, 2.0, 2.4, 2.9])
@pytest.mark.parametrize("timing", ["safe", "fast"])
def test_a_tap_on_the_map_x_taken_late_is_not_made_again(monkeypatch, tmp_path, timing, delay):
    """The map closing up to LATE_MS after the tap on its X: no second tap, which would land
    on the main screen's gear (the settings window under the hero step, or a false stop:
    review of the 89H9TQ fix, 2026-12-16)."""
    s = SlowClose(1920, 1009, delay=delay)
    s.idle = 0
    g = _game(monkeypatch, tmp_path, s, f"slow-close-{timing}-{delay}", Timing=timing)
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events].count("close") == 1 and s.map_closed == 1
    assert s.faults == [], s.faults


@pytest.mark.parametrize("key", ["main_moon", "main_sale", "main_gear", "snow_chest", "dragon"])
@pytest.mark.parametrize("style", ["classic", "new"])
def test_the_map_x_is_not_read_on_real_main_screens(monkeypatch, style, key):
    """Real main-screen crops with orange art or the gear in the top-right area
    (tests/test_close_x.py's fixture): neither reader sees an X, in either style. The bench's
    main screen is a flat colour (review of the 89H9TQ fix: a probe loosened to read the
    gear passed every test; the gear is 52 levels from its colour in the rect the bot
    searches, its variation 30)."""
    from firestone_bot import game as game_mod
    from firestone_bot.game import Game
    from firestone_bot.platform import capture
    from firestone_bot.platform.types import Rect, WindowInfo
    from firestone_bot.settings import Settings
    from tests.test_close_x import client_with

    img = client_with(key)
    h, w = img.shape[:2]
    c = Rect(0, 0, w, h)
    win = WindowInfo(1, "Firestone", 1, "Firestone.exe", c, c, True, False)
    monkeypatch.setattr(game_mod, "find_game_window", lambda: win)
    monkeypatch.setattr(capture, "grab", lambda r: img[r.y : r.y + r.h, r.x : r.x + r.w])
    g = Game(Settings())
    g.refresh_window()
    g.style = style
    assert not g.found(atlas.DIALOG_CLOSE_X)
    assert not map_redeem._map_x(g)


@pytest.mark.parametrize("style", ["classic", "new"])
def test_nothing_is_tapped_when_the_map_is_not_open(monkeypatch, tmp_path, style):
    """The map gone at the end (go_map gave up, or a stray tap left it): no X read, nothing
    tapped. big_close's blind tap would be on the classic main screen's gear, and its
    settings window would take the heroes' clicks (review of the 89H9TQ fix)."""
    s = screens.Scene(1920, 1009)
    s.on_main = True
    g = _game(monkeypatch, tmp_path, s, "no-map-" + style)
    g.style = style
    map_redeem._leave_map(g)
    assert s.events == [] and s.faults == []
    assert "Map: no X at the top right (the map is not open), nothing to close" in g.lines


@pytest.mark.parametrize("reader", ["look", "probe"])
def test_the_map_x_is_read_by_either_reader(monkeypatch, tmp_path, reader):
    """The map's X read by its look alone (the fixed probe missing it: a size or a game
    update it does not fit), or by the fixed probe alone (the look's capture failed):
    tapped either way, then read as gone."""
    s = screens.Scene(1920, 1009, corner_x=True)
    g = _game(monkeypatch, tmp_path, s, f"reader-{reader}")
    if reader == "look":
        found = g.found
        g.found = lambda p, variation=None: p is not atlas.DIALOG_CLOSE_X and found(p, variation)
    else:

        def fail(game):
            raise RuntimeError("capture failed")

        monkeypatch.setattr(map_redeem.close_x, "find_top_right", fail)
    map_redeem._leave_map(g)
    assert s.map_closed == 1 and s.faults == [], (s.events, s.faults)


def test_nothing_is_tapped_on_the_new_main_screen(monkeypatch, tmp_path):
    """New style: the main screen told by its mode button comes first (as in big_close),
    whatever reads as an X."""
    s = screens.Scene(1920, 1009)  # the map's X shows
    g = _game(monkeypatch, tmp_path, s, "new-main")
    g.style = "new"
    monkeypatch.setattr(map_redeem.layouts, "on_new_main_screen", lambda g: True)
    map_redeem._leave_map(g)
    assert s.events == [] and s.faults == []


@pytest.mark.parametrize("delay", [1.8, 2.6, 2.95])
def test_a_list_popup_shown_after_the_checks_is_closed_before_the_paid_reset(
    monkeypatch, tmp_path, delay
):
    """MapReset=1 with the reset offered and no idle troops: the list tap's popup up to
    LATE_MS late is closed by its X before the reset button is pressed (its confirm is a
    blind point; in fast timing the reset's read came before a popup 2.6 s late)."""
    s = screens.LateScene(1920, 1009, delay=delay)
    s.list_queue, s.idle = ["paid"], 0
    g = _game(monkeypatch, tmp_path, s, "late-reset", Timing="fast", MapReset="1")
    found = g.found
    g.found = lambda p, variation=None: p is atlas.MR_RESET_AVAILABLE or found(p, variation)
    at_reset, swallow = [], [0]
    move_to, click = g.move_to, g.click

    def move(p):
        if p is atlas.MR_RESET_BUTTON:
            s.tick()
            at_reset.append((s.popup, s.pending))  # none shown, none on its way
            swallow[0] = 2  # the reset's press and its confirm: not modelled
        move_to(p)

    def press():
        if swallow[0]:
            swallow[0] -= 1
        else:
            click()

    g.move_to, g.click = move, press
    map_redeem.map_redeem(g)
    assert at_reset == [(None, None)] and s.closed_x == 1, (at_reset, s.events)
    assert s.map_closed == 1 and s.faults == []  # then the map is left by its X


def test_the_look_is_dropped_after_the_final_alignment(monkeypatch, tmp_path):
    """A mission found only once the map was moved, and the final alignment moving the map
    (modelled: 120 px): the campaign's check must not compare the screen with the look taken
    before the last click, which would stop the visit."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start", "start"], 4
    calls = []

    def find(g):  # a second mission shows in place once the first runs (the second round)
        if s.map_offset:
            return []
        calls.append(1)
        return [(800, 500)] if len(calls) == 1 else [(800, 500), (900, 600)]

    monkeypatch.setattr(map_detect, "find_missions", find)

    def align(g):
        s.map_offset += 120

    monkeypatch.setattr(map_align, "align_map", align)
    claimed = []
    monkeypatch.setattr(map_redeem, "claim_campaign", lambda g: claimed.append(1))
    g = _game(monkeypatch, tmp_path, s, "final-align", Timing="fast", Campaign="1")
    map_redeem.map_redeem(g)
    assert claimed == [1] and s.faults == []
    assert not any("cannot read" in line for line in g.lines), g.lines


# --- a search beyond the edge cut short (review of 8558a26, F2) -----------------------------
NORTH = (1300, 26 + atlas.MAP_DETECT_SCROLL)  # Doomfire Island, seen once the map is dragged


def _cut_scene(monkeypatch, tmp_path, name, on_north):
    """No mission in place, Doomfire Island once the map is dragged down: `on_north(g)` is
    called when the bot searches there (a click on it opens nothing). The real Game's waits,
    drags and foreground check."""
    s = screens.Scene(1920, 1009)
    s.idle = 4
    scroll = atlas.MAP_DETECT_SCROLL
    g = _game(monkeypatch, tmp_path, s, name)

    def find(game):
        if s.map_offset == scroll:
            on_north(g)
            return [NORTH]
        return []

    monkeypatch.setattr(map_detect, "find_missions", find)
    monkeypatch.setattr(map_align, "align_map", lambda game: None)
    return s, g


def _drags(scene):
    return [e for e in scene.events if e[0] == "drag"]


def test_a_stop_while_the_map_is_dragged_down_sends_nothing_more(monkeypatch, tmp_path):
    """The Stop pressed during the search beyond the north edge: BotStopped from the next
    wait, and not one more input (the map stays down, said): the next alignment drags it up
    to look for its landmark, which lies under the bottom HUD (map_align.RECOVERY_OFF
    dropped)."""
    s, g = _cut_scene(monkeypatch, tmp_path, "cut-stop", lambda game: game.stop_event.set())
    g.vars[map_align.RECOVERY_OFF] = True
    with pytest.raises(BotStopped):
        map_start.map_start(g)
    assert s.map_offset == atlas.MAP_DETECT_SCROLL and len(_drags(s)) == 1 and s.faults == []
    assert map_align.RECOVERY_OFF not in g.vars
    assert "Map: stopped with the map dragged; the next alignment looks for it" in g.lines


def test_the_mouse_guards_pause_while_the_map_is_dragged_down_drags_it_back(monkeypatch, tmp_path):
    """The mouse guard's pause decided "new cycle" (UserInterrupted from the next wait, the
    guard's flag cleared): the map is dragged back before the runner goes on."""
    raised = []

    def guard(game):
        if raised == ["armed"]:
            raised.append("raised")
            raise UserInterrupted("restart")

    def arm(game):
        game.guard_check = guard
        raised.append("armed")

    s, g = _cut_scene(monkeypatch, tmp_path, "cut-guard", arm)
    with pytest.raises(UserInterrupted):
        map_start.map_start(g)
    assert raised == ["armed", "raised"]
    assert s.map_offset == 0 and len(_drags(s)) == 2 and s.faults == []


class _Away:
    """The runner's foreground guard as Game sees it: GameNotInFront for every input while
    the game is out of the front, `times` checks (None: until the test brings it back)."""

    def __init__(self):
        self.times = 0

    def check(self, g):
        if self.times is None or self.times > 0:
            if self.times:
                self.times -= 1
            raise GameNotInFront("the game window could not be brought to the front")
        return False


@pytest.mark.parametrize("times", [1, None])
def test_the_game_leaving_the_front_while_the_map_is_dragged_down(monkeypatch, tmp_path, times):
    """The game out of the front at the click on the dragged map: GameNotInFront goes up.
    In front again for the drag back, the map is dragged back. Still out, g.drag's check
    raises again: nothing is sent into another window, the map stays down, said, and the
    next alignment may drag it up to look for its landmark (map_align.RECOVERY_OFF dropped)."""
    away = _Away()

    def leave(game):
        away.times = times

    s, g = _cut_scene(monkeypatch, tmp_path, "cut-front", leave)
    g.front_guard = away
    g.vars[map_align.RECOVERY_OFF] = True
    with pytest.raises(GameNotInFront):
        map_start.map_start(g)
    assert not any(e[0] == "map" for e in s.events) and map_align.RECOVERY_OFF not in g.vars
    if times == 1:
        assert s.map_offset == 0 and len(_drags(s)) == 2
    else:
        assert s.map_offset == atlas.MAP_DETECT_SCROLL and len(_drags(s)) == 1
        assert (
            "Map: the map could not be dragged back after a search beyond its edge; the next "
            "alignment looks for it"
        ) in g.lines
