"""A map click, or a mission's Start, that opens another screen than a mission popup (the shop:
"it ends up in the shop (clicks the shop instead of the mission), both are quite close to
each other ... this repeats several times", a player, 2026-12-15, a shadow mission). The
screen is told by the strip around the tap beside (map_close.covered) on real captures, and
on the bench (tests/screens.py's ViewScene: the shop of captures/shop_now.png at every
shape) it is closed by its own X, never tapped elsewhere; the point is left alone for a while
(MapState's held points), also after the memory's reset, and the mission is still started
from another place of the map."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from firestone_bot.features import map_align, map_close, map_detect, map_redeem, map_start
from firestone_bot.game import BotStopped
from firestone_bot.inputguard import UserInterrupted
from firestone_bot.state import MapState, ahk_now
from firestone_bot.vision import atlas
from firestone_bot.vision.mission_popup import Popup
from tests import screens

# The centre's looks (map_close.look_of) of real 1920x1009 captures of the owner's game
# (captures/*.png, 2026-09..12; block means rounded): 10 maps (of other days, one dragged),
# 15 other screens (shop pages, the token and Rift shops, the battle pass, the emblem
# market, quests, the main screens of both styles, the character page, the guild, the
# Steam start, the events list, the hero upgrades), and 3 popups with the map they opened on
# (two mission popups and the Squad popup, which dims the screen).
LOOKS = {
    k: v.astype(np.float32)
    for k, v in np.load(Path(__file__).parent / "fixtures" / "map-looks-dec15.npz").items()
}
MAPS = [k for k in LOOKS if k.startswith("map:")]
VIEWS = [k for k in LOOKS if k.startswith("view:")]
POPUPS = [k for k in LOOKS if k.startswith("popup:")]


def test_the_strip_tells_a_view_from_a_popup_on_real_captures():
    """A view covers the strip whatever map it opened on; a popup on the map (dimming it or
    not) does not, and no map covers another (another day, the map dragged)."""
    assert len(MAPS) == 10 and len(VIEWS) == 15 and len(POPUPS) == 3
    for m in MAPS:
        for v in VIEWS:
            assert map_close.covered(LOOKS[m], LOOKS[v]), (m, v)
        for other in MAPS:
            assert not map_close.covered(LOOKS[m], LOOKS[other]), (m, other)
    for p in POPUPS:
        under = LOOKS["map:" + p.split(":")[2]]
        assert map_close.changed(under, LOOKS[p]), p  # closed as before: beside it
        assert not map_close.covered(under, LOOKS[p]), p


@pytest.mark.parametrize("w,h,placement", screens.cases())
def test_the_shop_is_a_view_with_its_x_at_every_shape(w, h, placement):
    """The bench's shop: no mission popup read, the strip covered, its X read in its place."""
    s = screens.ViewScene(w, h, placement, "smooth" if screens.k_of(w, h) <= 1.1 else "nearest")
    img = s.client_image("shop")
    assert map_close.mission_popup.read(img, (0, 0)).kind == map_close.NONE
    assert map_close.covered(map_close.look_of(s.client_image(None)), map_close.look_of(img))
    x = map_close.close_x.top_right(img)
    assert x is not None and s.x_box().contains(x.cx, x.cy)


def _game(monkeypatch, tmp_path, scene, name, timing="safe"):
    folder = tmp_path / name
    folder.mkdir(exist_ok=True)
    return screens.scene_game(monkeypatch, scene, folder, Timing=timing)


def _find(monkeypatch, scene, found):
    """find_missions answers `found[map offset]` (the labels mode); no alignment."""
    monkeypatch.setattr(
        map_detect, "find_missions", lambda g: list(found.get(scene.map_offset, []))
    )
    monkeypatch.setattr(map_align, "align_map", lambda g: None)


def _map_clicks(scene, since=0):
    return [e for e in scene.events[since:] if e[0] == "map"]


def _fixed(monkeypatch, points):
    """The fallback's fixed list, `points` in place of the listed ones; no alignment."""
    monkeypatch.setattr(map_start, "DETECT_MIN_SCALE", 2.0)
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    monkeypatch.setattr(map_start, "_listed_points", lambda: list(points))


def _held_spots(g, points):
    state, now = MapState.load(g.map_state_path), g.wall_time()
    return [p for p in points if state.is_held("spot", *p, now)]


CLICK_LINE = "Map: the mission click at ({}, {}){} opened another screen; closing it"
SPOT_LINE = (
    "Map: that spot is left alone for 6 h (the mission may be reached from another place of the "
    "map)"
)
POINT_LINE = "Map: that spot is left alone for 6 h"  # the fixed list clicks its listed point only
SPOT = (1533, 98)  # the "2 Squad" point under the honor "+" (logical, centre-anchored)
SCROLL = atlas.MAP_DETECT_SCROLL
REALIGN_LINE = "Map: idle troops left after a full search, re-aligning and retrying"
LEFT_OPEN_LINE = "Map: something since the last map click opened another screen; closing it"


class LateView(screens.LateScene, screens.ViewScene):
    """The shop (or a start popup) opening `delay` s after the click that opens it."""


@pytest.mark.parametrize(
    "shape", [(1920, 1009, "centre"), (1280, 1024, "top"), (3440, 1440, "centre")]
)
def test_a_click_that_opens_the_shop(monkeypatch, tmp_path, shape):
    """The click opens the shop: closed by one tap on its X (nothing else tapped on it),
    captured once; the spot is left alone and the mission, not taken as tried, is started
    from the pass with the map dragged down. The next visit, its memory cleared, leaves the
    spot alone."""
    s = screens.ViewScene(*shape)
    s.queue, s.idle = ["shop", "start"], 2
    found = {0: [SPOT], SCROLL: [(SPOT[0], SPOT[1] + SCROLL)]}
    _find(monkeypatch, s, found)
    g = _game(monkeypatch, tmp_path, s, "click")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1 and s.started == 1
    assert REALIGN_LINE not in g.lines  # started in the first full search
    assert s.clicks_on("shop") == [s.clicks_on("shop")[0]]
    assert CLICK_LINE.format(*SPOT, "") in g.lines and SPOT_LINE in g.lines
    assert g.diagnostics.count("mission-click-other-screen.png") == 1
    assert s.map_offset == 0
    # the next visit: the memory cleared, the shop would open again there
    MapState.load(g.map_state_path).reset()
    s.queue, s.idle = ["shop"], 2
    found[SCROLL] = []
    n = len(s.events)
    assert map_start.map_start(g) is True
    assert _map_clicks(s, n) == [] and s.views == 1 and s.faults == []
    assert "Map: 1 mission icon(s) detected on the screen, 1 left alone" in "".join(g.lines)


@pytest.mark.parametrize("delay", [1.2, 3.5])
def test_a_shop_that_opens_late_is_held_too(monkeypatch, tmp_path, delay):
    """The shop opens 1.2 s after the click (a hitch of the game), after the first read:
    the wait for a late popup sees it; 3.5 s after it, past that wait (LATE_MS), the troops'
    probe misses on it (the shop hides it) and the check made then sees it (Watch.on_other).
    It is closed and held the same way."""
    s = LateView(1920, 1009, delay=delay)
    s.queue, s.idle = ["shop"], 2
    _find(monkeypatch, s, {0: [SPOT]})
    g = _game(monkeypatch, tmp_path, s, "late")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.early == [] and s.views == s.view_closed == 1
    assert SPOT_LINE in g.lines
    assert (LEFT_OPEN_LINE in g.lines) == (delay > map_start.LATE_MS / 1000), g.lines
    assert MapState.load(g.map_state_path).is_held("spot", *SPOT, now=g.wall_time())


@pytest.mark.parametrize("back", ["map", "popup"])
def test_a_start_that_opens_the_shop(monkeypatch, tmp_path, back):
    """The Start opens the shop: closed by its X (the start popup under it, when it shows
    again, closed beside it), not counted as started; the mission is left alone for 30 min,
    then started."""
    s = screens.ViewScene(1920, 1009, start_opens=True, back_to_popup=back == "popup")
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "start-" + back)
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 0 and s.views == s.view_closed == 1
    assert s.closed_out == (back == "popup")
    what = "the Start after the mission click at (800, 500)"
    assert f"Map: {what} opened another screen; closing it" in g.lines
    assert "Map: that mission is left alone for 30 min" in g.lines
    assert g.diagnostics.count("mission-start-other-screen.png") == 1
    # 20 min later: left alone (also after the memory's reset); 31 min later: started
    s.queue, s.idle, s.start_opens = ["start"], 2, False
    s.clock.t += 20 * 60
    n = len(s.events)
    assert map_start.map_start(g) is True
    assert _map_clicks(s, n) == [] and s.started == 0
    s.clock.t += 11 * 60
    assert map_start.map_start(g) is True
    assert s.started == 1 and s.faults == []


def test_a_view_whose_x_is_not_read_is_not_tapped(monkeypatch, tmp_path):
    """No X read on the view: nothing is tapped on it (the tap beside would land on a deal or
    a price), the map section stops (the runner's recovery takes over) and the spot is held
    for the next visits."""
    s = screens.ViewScene(1920, 1009, no_x=True)
    s.queue, s.idle = ["shop"], 2
    _find(monkeypatch, s, {0: [SPOT]})
    g = _game(monkeypatch, tmp_path, s, "no-x")
    assert map_start.map_start(g) is False
    assert s.faults == [] and s.popup == "shop" and s.clicks_on("shop") == []
    assert map_close.VIEW_STUCK_LINE in g.lines
    assert MapState.load(g.map_state_path).is_held("spot", *SPOT, now=g.wall_time())


def test_the_fixed_list_holds_a_point_whose_click_opens_the_shop(monkeypatch, tmp_path):
    """The fallback's fixed list: the listed point whose click opened the shop is left alone,
    also in the second round after the memory's reset and at the next visit."""
    _fixed(monkeypatch, [(1255, 853), (1300, 600)])
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = ["shop", "start"], 2
    g = _game(monkeypatch, tmp_path, s, "points")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1 and s.started == 1
    line = "Map: the mission click at the listed point (1255, 853) opened another screen"
    assert any(m.startswith(line) for m in g.lines) and POINT_LINE in g.lines
    # the next visit: (1300, 600) is clicked again in the second round, (1255, 853) is not
    s.queue, s.idle = [], 2
    n = len(s.events)
    assert map_start.map_start(g) is True
    clicks = _map_clicks(s, n)
    assert len(clicks) == 1 and s.faults == [], clicks
    assert abs(clicks[0][2] - (600 - 31)) <= 1  # client y of the listed (1300, 600)


def test_a_click_in_the_pass_with_the_map_dragged_holds_the_screen_spot(monkeypatch, tmp_path):
    """The click that opens the shop is the one in the pass with the map dragged down: the spot
    on the screen is held, not the mission's place with the map in place (its mission is not
    taken as tried), so the next visit's dragged pass, its memory cleared, leaves that spot
    alone."""
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = ["shop"], 2
    _find(monkeypatch, s, {SCROLL: [SPOT]})
    g = _game(monkeypatch, tmp_path, s, "dragged")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert CLICK_LINE.format(*SPOT, " (map moved down)") in g.lines
    state, now = MapState.load(g.map_state_path), g.wall_time()
    assert state.is_held("spot", *SPOT, now)
    assert not state.is_held("spot", SPOT[0], SPOT[1] - SCROLL, now)
    state.reset()
    s.queue, s.idle = ["shop"], 2
    n = len(s.events)
    assert map_start.map_start(g) is True
    assert _map_clicks(s, n) == [] and s.views == 1 and s.faults == []


def test_a_start_in_the_pass_with_the_map_dragged_holds_the_mission_place(monkeypatch, tmp_path):
    """The Start that opens the shop is pressed in the pass with the map dragged down: the
    mission is held at its place with the map in place, so 20 min later the map in place,
    which shows it there, leaves it alone."""
    s = screens.ViewScene(1920, 1009, start_opens=True)
    s.queue, s.idle = ["start"], 2
    found = {SCROLL: [(800, 500)]}
    _find(monkeypatch, s, found)
    g = _game(monkeypatch, tmp_path, s, "dragged-start")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1 and s.started == 0
    assert MapState.load(g.map_state_path).is_held("mission", 800, 500 - SCROLL, g.wall_time())
    s.queue, s.idle = ["start"], 2
    s.clock.t += 20 * 60
    found.clear()
    found[0] = [(800, 500 - SCROLL)]
    n = len(s.events)
    assert map_start.map_start(g) is True
    assert _map_clicks(s, n) == [] and s.views == 1 and s.faults == []


def test_a_late_start_popup_whose_start_opens_the_shop(monkeypatch, tmp_path):
    """The fixed list's north point (dragged 80 px to reach it) shows its start popup 3.5 s
    late, past its wait: seen before the next point, with no look of the map before it (the
    drag back dropped it), and its Start opens the shop. The look taken on the popup tells the
    shop: nothing clicked or dragged on it, closed by its X, the mission held."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = LateView(1920, 1009, delay=3.5, start_opens=True)
    s.queue, s.idle = ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "late-start")
    map_start.map_start(g)
    assert s.faults == [] and s.started == 0 and s.views == s.view_closed == 1
    assert [e for e in s.events if e[3] == "shop" and e[0] != "screen"] == []
    assert "Map: that mission is left alone for 30 min" in g.lines
    assert MapState.load(g.map_state_path).is_held("mission", 1300, 60, g.wall_time())


def test_the_north_point_wait_holds_the_last_point(monkeypatch, tmp_path):
    """Before a north point's drag, the wait for the last point's late popup sees the shop that
    point opened 1.6 s late: closed by its X, that point held (not clicked again in the second
    round) and its click not taken as tried."""
    _fixed(monkeypatch, [(1255, 853), (1533, 98)])
    s = LateView(1920, 1009, delay=1.6)
    s.queue, s.idle = ["shop"], 2
    g = _game(monkeypatch, tmp_path, s, "north-wait")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert LEFT_OPEN_LINE in g.lines and POINT_LINE in g.lines and SPOT_LINE not in g.lines
    state = MapState.load(g.map_state_path)
    assert state.is_held("spot", 1255, 853, g.wall_time())
    assert not state.was_clicked(1255, 853)
    assert len([e for e in _map_clicks(s) if e[2] == 853 - 31]) == 1


def test_the_fixed_list_holds_both_points_when_the_shop_may_be_the_last_ones(monkeypatch, tmp_path):
    """The fixed list reads each point once, 1 s after its click: a shop the last point opened
    1.6 s late is read after the next click. Both points are held, and the next visit opens no
    shop (the next one alone held: each visit held another point and the shop opened again)."""
    points = [(1255, 853), (1300, 600)]
    _fixed(monkeypatch, points)
    s = LateView(1920, 1009, delay=1.6)
    s.queue, s.idle = ["shop"], 2
    g = _game(monkeypatch, tmp_path, s, "both")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert s.early, "the second point was clicked before the late shop showed"
    assert _held_spots(g, points) == points
    assert any("so is the point clicked before" in line for line in g.lines), g.lines
    s.queue, s.idle = ["shop"], 2
    n = len(s.events)
    assert map_start.map_start(g) is True
    assert _map_clicks(s, n) == [] and s.views == 1


def test_the_fixed_list_holds_only_the_points_clicked_less_than_late_ms_before(
    monkeypatch, tmp_path
):
    """A run of points that show nothing, clicked 1 s apart, then one whose click opens the
    shop: the points clicked less than LATE_MS before it are held with it, not the whole run (a
    screen of a point clicked 4 or 5 s before would have been read after its own click)."""
    points = [(780, 845), (812, 637), (1255, 853), (1300, 600), (1424, 777), (900, 700)]
    _fixed(monkeypatch, points)
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = [None] * 5 + ["shop"], 2
    g = _game(monkeypatch, tmp_path, s, "run")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    held = _held_spots(g, points)  # the third, clicked 3.0 s before the shop's: the bound
    assert all(p in held for p in points[3:]) and not {points[0], points[1]} & set(held), held
    line = "Map: that spot is left alone for 6 h; so are the 2 points clicked before"
    assert any(m.startswith(line) for m in g.lines), g.lines


def test_a_north_point_after_an_empty_one_holds_itself_only(monkeypatch, tmp_path):
    """A north point is clicked after the wait for the last point's late popup and its drag,
    LATE_MS after it at least: a screen read after its click is its own."""
    points = [(1255, 853), (1533, 98)]
    _fixed(monkeypatch, points)
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = [None, "shop"], 2
    g = _game(monkeypatch, tmp_path, s, "north-own")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert _held_spots(g, points) == [(1533, 98)]
    assert not any("clicked before" in line for line in g.lines), g.lines


def test_a_start_after_an_empty_point_holds_its_own_mission_only(monkeypatch, tmp_path):
    """The Start of a point clicked less than LATE_MS after one that showed nothing opens the
    shop: the Start's screen is that mission's own, held 30 min; neither spot is held."""
    points = [(780, 845), (812, 637)]
    _fixed(monkeypatch, points)
    s = screens.ViewScene(1920, 1009, start_opens=True)
    s.queue, s.idle = [None, "start"], 2
    g = _game(monkeypatch, tmp_path, s, "start-own")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 0 and s.views == s.view_closed == 1
    state, now = MapState.load(g.map_state_path), g.wall_time()
    assert state.is_held("mission", 812, 637, now) and not state.is_held("mission", 780, 845, now)
    assert _held_spots(g, points) == []


class SecondRead(screens.ViewScene):
    """The first map click's popup shows at the bot's `nth` read after the click (2: a few ms
    past the read 1 s after it), the next ones at once. `click_reads`: the bot's reads made
    before each map click."""

    def __init__(self, *a, nth: int = 2, **k):
        super().__init__(*a, **k)
        self.nth = nth
        self.armed: list | None = None
        self.done = False
        self.click_reads: list[int] = []

    def press(self, x, y):
        if self.source == "map":
            self.click_reads.append(self.reads)
        if self.source == "map" and self.popup is None and not self.done and self.queue:
            self.events.append(("map", x, y, None))
            self.armed, self.done = [self.queue.pop(0), self.nth], True
            return
        super().press(x, y)

    def on_read(self):
        if self.armed is not None:
            self.armed[1] -= 1
            if self.armed[1] <= 0:
                self._open(self.armed[0])
                self.armed = None


def test_a_point_whose_late_popup_was_seen_is_not_held_for_the_next_screen(monkeypatch, tmp_path):
    """The first point's popup (in progress) shows at the check before the next click and is
    closed there: that point came to something. The next point, clicked less than LATE_MS
    later, opens the shop: it alone is held."""
    points = [(780, 845), (812, 637)]
    _fixed(monkeypatch, points)
    s = SecondRead(1920, 1009)
    s.queue, s.idle = ["paid", "shop"], 4
    g = _game(monkeypatch, tmp_path, s, "seen")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.views == s.view_closed == 1
    assert _held_spots(g, points) == [(812, 637)]


def test_a_start_popup_shown_during_the_north_drag_holds_the_last_points_mission(
    monkeypatch, tmp_path
):
    """A point's start popup shows 3.5 s late, during the next (north) point's drag: seen
    there, with no look of the map before it, and its Start opens the shop: that point's
    mission is held."""
    _fixed(monkeypatch, [(780, 845), (1207, 32)])
    s = LateView(1920, 1009, delay=3.5, start_opens=True)
    s.queue, s.idle = ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "drag-start")
    map_start.map_start(g)
    assert s.faults == [] and s.started == 0 and s.views == s.view_closed == 1
    assert f"Map: the Start after {map_start.LEFT_OPEN_WHAT} opened another screen" in "".join(
        g.lines
    )
    assert MapState.load(g.map_state_path).is_held("mission", 780, 845, g.wall_time())


def test_a_speed_up_that_opens_the_shop_is_a_gem_met(monkeypatch, tmp_path):
    """A free speed-up whose press opens the shop: not confirmed free (a gem met, captured),
    the shop closed by its X."""
    s = screens.ViewScene(1920, 1009)
    s.after_free, s.list_queue = "shop", ["free"]
    g = _game(monkeypatch, tmp_path, s, "speed-up")
    assert map_redeem._checks(g) is True
    assert s.faults == [] and s.speed_ups == 1 and s.views == s.view_closed == 1
    assert g.vars[map_redeem.GEM_SEEN] == 1 and "mission-gem-dialog.png" in g.diagnostics
    assert "Mission Check: another screen opened after a speed-up click: not confirmed" in g.lines


def test_a_speed_up_that_opens_the_shop_is_pressed_once_a_visit(monkeypatch, tmp_path):
    """The same mission under 3 minutes shows its free speed-up at every tap on the list: it
    is pressed once, not once per tap (a shop each time)."""
    s = screens.ViewScene(1920, 1009)
    s.after_free, s.list_queue = "shop", ["free"] * map_redeem.CHECKS_CAP
    g = _game(monkeypatch, tmp_path, s, "speed-ups")
    assert map_redeem._checks(g) is True
    assert s.faults == [] and s.speed_ups == 1 and s.views == 1


def test_a_list_tap_that_opens_the_shop(monkeypatch, tmp_path):
    """The tap on the mission list opens the shop: closed by its X, said."""
    s = screens.ViewScene(1920, 1009)
    s.list_queue = ["shop"]
    g = _game(monkeypatch, tmp_path, s, "list")
    assert map_redeem._checks(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert "Map: the tap on the mission list opened another screen; closing it" in g.lines


def test_a_strip_of_one_colour_has_no_pattern_to_follow():
    """Open sea, a black screen: no correlation to compute. A pattern that shows where the
    strip was of one colour, or most of the strip moving, covers it: every view that moves the
    strip's blocks past the gate (COVER_MOVED) is covered, the shop's pages at every level (a
    view moving fewer blocks than the gate over a synthetic flat strip is not; none over
    G8N62Y's real ones), also where the strip's top rows keep the level but show a pattern (the
    battle pass at 130); a flat strip that hardly moved is still the map."""
    cols, rows = map_close.LOOK_GRID[1], map_close.COVER_ROWS
    for level in (40.0, 60.0, 77.0, 100.0, 130.0, 140.0):
        flat = np.full_like(LOOKS[MAPS[0]], level)
        for v in VIEWS:
            diff = np.abs(LOOKS[v][:rows, cols:] - level).mean(axis=2)
            if (diff > map_close.LOOK_LEVELS).mean() >= map_close.COVER_MOVED:
                assert map_close.covered(flat, LOOKS[v]), (level, v)  # no miss but the gate's
            if v.startswith("view:shop"):
                assert map_close.covered(flat, LOOKS[v]), (level, v)
        assert not map_close.covered(flat, flat + 1.0)
        assert not map_close.covered(flat, flat * 0.9)  # a little darker: still the map
    assert map_close.covered(LOOKS[MAPS[0]], np.zeros_like(LOOKS[MAPS[0]]))


def test_a_flat_strip_that_stays_flat_is_no_view_under_half_moved():
    """Open sea dimmed unevenly (a third of its blocks past LOOK_LEVELS, the others a little
    less): still of about one colour (no pattern of COVER_FLAT_VIEW levels), under
    COVER_FLAT_MOVED moved: the map under a popup that dims it, no view."""
    cols, rows = map_close.LOOK_GRID[1], map_close.COVER_ROWS
    for rest in (map_close.LOOK_LEVELS - 1.0, 30.0):
        a, b = np.full_like(LOOKS[MAPS[0]], 100.0), np.full_like(LOOKS[MAPS[0]], 100.0 - rest)
        b[::3, cols:] = 100.0 - (map_close.LOOK_LEVELS + 1.0)
        assert 0.9 < b[:rows, cols:].mean(axis=2).std() < map_close.COVER_FLAT_VIEW
        assert not map_close.covered(a, b), rest


def test_a_screen_of_one_colour_over_the_map_covers_it():
    """A screen of one dark colour over each real map moves most of the strip: covered."""
    for m in MAPS:
        assert map_close.covered(LOOKS[m], np.full_like(LOOKS[m], 60.0)), m


def test_the_squad_popups_dim_with_a_notification_under_it_is_no_view():
    """The Squad popup dims the map (its pattern kept, only darker) while a dark notification
    covers the strip's bottom quarter only (a 230 px stack at 1920x1009): the correlation counts
    the upper COVER_ROWS rows only, so the dim is still a popup on the map, closed beside it
    (over all the rows it would read as a view: 0.59). A light one from about 235 px, or a
    dark one from 400, reaches the rows counted: the dim then reads as a view, its spot held,
    closed by its own X under a notification that outlasts the wait for one (NOTE_POLLS),
    beside it once the notification has gone (reviews of 2026-12-15, third and fourth
    rounds)."""
    cols = map_close.LOOK_GRID[1]
    dim = LOOKS["popup:map_pin_63:map_pin_50"].copy()
    dim[-6:, cols:] = 43.0
    assert not map_close.covered(LOOKS["map:map_pin_50"], dim)


def test_a_notification_in_the_corner_is_no_view_on_real_captures():
    """A desktop notification over the client's bottom-right corner (a Windows 11 toast,
    160 px tall at 1920x1009) covers the strip's bottom rows only, which do not count; a stack
    of them 420 px tall covers rows that do, but not the strip's top rows, also while two of
    their blocks change (an icon's animation on the map), nor one from just under them (0.58
    of the client's height); one that reaches the last of the top rows (0.62) covers the
    strip, but the centre did not change: no view over any real map."""
    cols, top = map_close.LOOK_GRID[1], map_close.COVER_TOP
    for m in MAPS:
        low, tall, edge = LOOKS[m].copy(), LOOKS[m].copy(), LOOKS[m].copy()
        low[-4:, cols:] = 43.0
        tall[-11:, cols:] = 43.0
        under = LOOKS[m].copy()
        under[top:, cols:] = 43.0  # from just under the top rows
        assert not map_close.covered(LOOKS[m], under), m
        edge[top - 1 :, cols:] = 43.0  # from the last of the top rows down
        animated = tall.copy()
        animated[2, cols : cols + 2] = np.clip(animated[2, cols : cols + 2] + 60.0, 0, 255)
        assert not map_close.covered(LOOKS[m], low), m
        assert not map_close.covered(LOOKS[m], tall), m
        assert not map_close.covered(LOOKS[m], animated), m
        assert map_close.covered(LOOKS[m], edge), m
        assert not map_close.over_map(LOOKS[m], LOOKS[m], edge), m


class ToastScene(screens.Scene):
    """The map, with a desktop notification `toast_h` px tall (`toast_w` px wide, `margin` px
    from the client's bottom-right corner, or its top-right one with `top`: a Windows 11 toast
    over a maximised client at 100 %, dark; `colour` 243 for the light mode) shown for `life`
    s from `toast_after` s after the first map click, or after the first Start pressed (`on`
    "start"). A tap on the map's own X (it leaves the map in the game) is a fault."""

    def __init__(
        self,
        *a,
        toast_h: int = 160,
        toast_after: float = 0.3,
        on: str = "click",
        top: bool = False,
        toast_w: int = 364,
        margin: int = 12,
        colour: int = 43,
        life: float = 6.0,
        **k,
    ):
        super().__init__(*a, **k)
        self.toast_h, self.toast_after, self.on, self.top = toast_h, toast_after, on, top
        self.toast_w, self.margin, self.colour, self.life = toast_w, margin, colour, life
        self.toast_from: float | None = None
        # the map's own X: client (1846, 52) at 1920x1009, top-right anchored, canvas-scaled
        k_ = screens.k_of(self.w, self.h)
        cx, cy = self.client.x + self.w - (1920 - 1846) * k_, self.client.y + 52 * k_
        self.map_x = screens.SBox(cx - 34 * k_, cy - 34 * k_, cx + 34 * k_, cy + 34 * k_)

    def _toast(self) -> bool:
        t = self.now()
        return self.toast_from is not None and self.toast_from <= t < self.toast_from + self.life

    def client_image(self, popup):
        img = super().client_image(popup)
        if not self._toast():
            return img
        x2 = self.w - self.margin
        y1 = self.margin if self.top else self.h - self.margin - self.toast_h

        def draw():
            out = img.copy()
            out[max(0, y1) : y1 + self.toast_h, max(0, x2 - self.toast_w) : x2] = self.colour
            return out

        key = (popup, self.toast_h, self.toast_w, self.margin, self.top, self.colour)
        return screens._cached(self._key("toast", *key), draw)

    def press(self, x, y):
        self.tick()
        if self.popup is None and self.source is None and self.map_x.contains(x, y):
            self.faults.append(f"the map's own X tapped at ({x}, {y})")
        started = self.started
        super().press(x, y)
        if self.toast_from is None and (
            (self.on == "click" and self.source == "map")
            or (self.on == "start" and self.started > started)
        ):
            self.toast_from = self.now() + self.toast_after


def _toasted(s):
    """The looks of the scene's map without and with its notification."""
    base = map_close.look_of(s.client_image(None))
    s.toast_from = s.now()
    toasted = map_close.look_of(s.client_image(None))
    s.toast_from = None
    return base, toasted


@pytest.mark.parametrize("toast_h", [160, 420, 590, 640])
@pytest.mark.parametrize("queue,on", [([], "click"), (["start"], "click"), (["start"], "start")])
def test_a_notification_over_the_corner_is_no_view(monkeypatch, tmp_path, toast_h, queue, on):
    """A notification slides over the client's bottom-right corner after a map click (that
    opened nothing, or a start popup) or after the Start (once the look on the popup is taken):
    no view, so the map's own X, where a view's is read, is not tapped, nothing is held and the
    search goes on (review of 2026-12-15). 160 px: the strip's rows that count are left alone;
    420 and 590 px: they are, not the strip's top rows; 640 px (0.63 of the client's height):
    those are too, the centre is not."""
    s = ToastScene(1920, 1009, toast_h=toast_h, on=on, toast_after=0.1 if on == "start" else 0.3)
    base, toasted = _toasted(s)
    assert map_close.covered(base, toasted) == (toast_h > 600)
    assert not map_close.changed(base, toasted)
    s.queue, s.idle = list(queue), 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == len(queue)
    assert s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


class LateToast(ToastScene, screens.LateScene):
    """A start popup that opens `delay` s after its click, and a notification after its Start."""


@pytest.mark.parametrize("toast_h,top", [(640, False), (300, True)])
def test_a_notification_after_a_late_start_is_waited_out(monkeypatch, tmp_path, toast_h, top):
    """The fixed list's north point shows its start popup 3.5 s late, seen with no look of the
    map before its click: only the strip beside the popup tells a view the Start opens. A
    notification slides over the strip after the Start (a stack at the bottom right 0.63 of the
    client's height, or one at its top right over the map's own X): it is waited out, the
    mission counted, nothing held, the map's X not tapped (review of 2026-12-15)."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = LateToast(1920, 1009, delay=3.5, toast_h=toast_h, top=top, on="start", toast_after=0.1)
    base, toasted = _toasted(s)
    assert map_close.covered(base, toasted)
    s.queue, s.idle = ["start"], 4
    g = _game(monkeypatch, tmp_path, s, "late-toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1 and s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


class SlowClose(ToastScene):
    """The Start starts the mission at once, its popup goes `close_after` s later (a game that
    hitches): the wait for it to go ends as it goes."""

    def __init__(self, *a, close_after: float = 3.4, **k):
        super().__init__(*a, **k)
        self.close_after = close_after
        self.due: float | None = None

    def tick(self):
        super().tick()
        if self.due is not None and self.now() >= self.due:
            self._open(None)
            self.due = None

    def press(self, x, y):
        self.tick()
        if (
            self.popup == "start"
            and self.source is None
            and any(b.contains(x, y) for b in self.part("start", "start"))
        ):
            self.events.append(("screen", x, y, "start"))
            self.started += 1
            self.idle = max(0, self.idle - self.squads)
            self.due = self.now() + self.close_after
            if self.on == "start" and self.toast_from is None:
                self.toast_from = self.now() + self.toast_after
            return
        super().press(x, y)


def test_a_start_popup_slow_to_go_under_a_notification_is_no_view(monkeypatch, tmp_path):
    """The start popup goes 3.4 s after its Start, at the last read of the wait for it, under a
    notification 0.63 of the client's height that slid in after the look on the popup: the
    centre is back as before the click, so no view; nothing is tapped on the map and nothing
    is held."""
    s = SlowClose(1920, 1009, toast_h=640, on="start", toast_after=0.1)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "slow-close")
    map_start.map_start(g)
    assert s.faults == [] and s.started == 1 and s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


def test_a_second_close_try_under_a_notification_taps_beside(monkeypatch, tmp_path):
    """A close try after the first: a notification 0.63 of the client's height covers the
    strip, but the centre is as before the click: not a view, so the tap beside, not the map's
    own X."""
    s = ToastScene(1920, 1009, toast_h=640)
    g = _game(monkeypatch, tmp_path, s, "close-point")
    before = map_close.look(g)
    s.toast_from = s.now()
    now = map_close.look(g)
    assert map_close.covered(before, now) and not map_close.changed(before, now)
    point = map_close._close_point(g, Popup(kind=map_close.UNREAD), 1, before, before)
    assert point == map_close.beside(g)


# --- the third review of 2026-12-15: the reads and the waits around a late screen ---------------
T0 = 1000.0  # the bench's clock at its start (screens.Clock)


@pytest.mark.parametrize("labels", [False, True])
def test_a_shop_that_opens_at_any_read_before_the_next_click_is_seen(monkeypatch, tmp_path, labels):
    """The first click's shop shows at any of the bot's reads from that click to the next
    click, the look of the map taken just before it included (it showed after the check before
    that click: the look of the shop was taken for the map's, the click landed on it, nothing
    held; review of 2026-12-15, third round): seen, closed by its X, that click's point held,
    nothing clicked on it. The fixed list, and the labels."""
    points = [(800, 500), (1100, 600)] if labels else [(780, 845), (812, 637), (1255, 853)]

    def run(nth, name):
        s = SecondRead(1920, 1009, nth=nth)
        s.queue, s.idle = ["shop"], 4 if labels else 2
        if labels:
            _find(monkeypatch, s, {0: list(points)})
        else:
            _fixed(monkeypatch, points)
        g = _game(monkeypatch, tmp_path, s, name)
        return s, g, map_start.map_start(g)

    probe, _g, _r = run(10**6, "probe")  # the shop never shows: the reads between the clicks
    first, second = probe.click_reads[:2]
    assert second - first >= 3
    for nth in range(1, second - first + 1):
        s, g, r = run(nth, f"nth-{nth}")
        assert r is True and s.faults == [] and s.popup is None, (nth, s.faults)
        assert s.views == s.view_closed == 1, nth
        assert MapState.load(g.map_state_path).is_held("spot", *points[0], g.wall_time()), nth


class Planned(screens.ViewScene):
    """Map click i opens `plan[i]`: (a popup, the virtual s after the click it shows at; 0: at
    once), or (None, 0): nothing. Every read of the client costs `read_cost` virtual s (the
    game's reads take 15..35 ms). The map clicks are kept with their time (s since the bench's
    start) and what was open under them."""

    def __init__(self, *a, plan=(), read_cost: float = 0.0, **k):
        super().__init__(*a, **k)
        self.plan, self.read_cost = list(plan), read_cost
        self.due: list[tuple[str, float]] = []
        self.map_clicks: list[tuple[float, int, int, str | None]] = []

    def tick(self) -> None:
        super().tick()
        for popup, at in [d for d in self.due if self.now() >= d[1]]:
            self.due.remove((popup, at))
            if self.popup is None:
                self._open(popup)

    def on_read(self) -> None:
        super().on_read()
        self.clock.t += self.read_cost

    def press(self, x: int, y: int) -> None:
        self.tick()
        if self.source == "map":
            self.map_clicks.append((round(self.now() - T0, 3), x, y, self.popup))
            if self.popup is None:
                self.events.append(("map", x, y, None))
                popup, delay = self.plan.pop(0) if self.plan else (None, 0.0)
                if popup is not None and delay <= 0:
                    self._open(popup)
                elif popup is not None:
                    self.due.append((popup, self.now() + delay))
                return
        super().press(x, y)

    def on_the_view(self) -> list:
        """The map clicks and drags made on the view."""
        drags = [e for e in self.events if e[0] == "drag" and e[3] == self.VIEW]
        return [c for c in self.map_clicks if c[3] == self.VIEW] + drags


def _late_shop(monkeypatch, tmp_path, name, points, culprit, delay, read_cost=0.0):
    """The fixed list with `points` at 1366x697, the click on points[culprit] opening the shop
    `delay` s late, the others nothing; each read of the client `read_cost` s."""
    _fixed(monkeypatch, points)
    plan = [(None, 0.0)] * len(points)
    plan[culprit] = ("shop", delay)
    s = Planned(1366, 697, plan=plan, read_cost=read_cost)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, name)
    return s, g, map_start.map_start(g)


NORTH_WAITS = {  # the points, the one whose shop is late
    "before a north point": ([(1608, 119), (1534, 123), (1440, 140), (1207, 32)], 2),
    "a north point's own": ([(1255, 853), (1207, 32), (1300, 600)], 1),
}


@pytest.mark.parametrize(
    "wait,read_cost,delay",
    [
        ("before a north point", 0.035, 2.8),
        ("before a north point", 0.015, 2.95),
        ("a north point's own", 0.015, 2.9),
        ("a north point's own", 0.03, 2.99),
    ],
)
def test_the_wait_for_a_late_screen_reads_last_at_late_ms(
    monkeypatch, tmp_path, wait, read_cost, delay
):
    """A shop that shows less than LATE_MS after its click, but after the wait's read that came
    up to LATE_POLL_MS before LATE_MS (the wait before a north point's drag, or that point's
    own before the drag back: each drag drops the look before the click): the wait reads last
    at LATE_MS, sees it and holds its point; the drag and the next click are not made on it
    (review of 2026-12-15, third round)."""
    points, culprit = NORTH_WAITS[wait]
    s, g, r = _late_shop(monkeypatch, tmp_path, "late-ms", points, culprit, delay, read_cost)
    assert r is True and s.faults == [] and s.popup is None
    assert s.on_the_view() == [] and s.views == s.view_closed == 1
    assert points[culprit] in _held_spots(g, points)


@pytest.mark.parametrize("delay", [1.2, 2.9])
def test_the_fixed_lists_last_click_is_waited_out(monkeypatch, tmp_path, delay):
    """The fixed list's last click (its second round's last point) opens the shop `delay` s
    late: the list waits it out until LATE_MS after that click before it ends, closes it and
    holds the point, instead of leaving it open under map_redeem's next tap (the campaign's
    icon, on a deal card of the shop; review of 2026-12-15, third round)."""
    points = [(1255, 853), (1300, 600)]
    _fixed(monkeypatch, points)
    s = Planned(1366, 697, plan=[(None, 0.0)] * 3 + [("shop", delay)], read_cost=0.03)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "last")
    assert map_start.map_start(g) is True
    s.clock.t += 5.0
    s.tick()
    assert s.faults == [] and s.popup is None and s.due == []
    assert s.views == s.view_closed == 1 and s.on_the_view() == []
    assert (1300, 600) in _held_spots(g, points)


class ProbeMiss(Planned):
    """Planned, the troops' probe missing from the `miss_at`th map click on (the troops sent off
    elsewhere, or a probe the game hides)."""

    def __init__(self, *a, miss_at: int = 2, **k):
        super().__init__(*a, **k)
        self.miss_at = miss_at

    def troops_shown(self) -> bool:
        return len(self.map_clicks) < self.miss_at and super().troops_shown()


@pytest.mark.parametrize("delay", [1.2, 2.9])
def test_a_click_whose_probe_misses_is_waited_out_before_the_list_ends(
    monkeypatch, tmp_path, delay
):
    """The troops' probe misses right after a fixed-list click that showed nothing, whose shop
    opens `delay` s late: the list waits that click out until LATE_MS before it ends, and the
    shop is closed and its point held, not left open under map_redeem's next tap (review of
    2026-12-15, third round)."""
    points = [(1255, 853), (1300, 600), (1424, 777)]
    _fixed(monkeypatch, points)
    s = ProbeMiss(1366, 697, plan=[(None, 0.0), ("shop", delay)], read_cost=0.03)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "probe-miss")
    assert map_start.map_start(g) is True
    s.clock.t += 5.0
    s.tick()
    assert s.faults == [] and s.popup is None and s.due == [] and len(s.map_clicks) == 2
    assert s.views == s.view_closed == 1 and s.on_the_view() == []
    assert (1300, 600) in _held_spots(g, points)


def test_the_points_held_with_a_screen_seen_at_the_check_are_bounded_by_the_clicks_read(
    monkeypatch, tmp_path
):
    """The third point's shop shows just after that point's own read (reads of 30 ms), seen by
    the check before the fourth click: that read showed nothing, so the first point, clicked
    3.2 s before it, is not held with the second and the third."""
    points = [(780, 845), (812, 637), (1255, 853), (1300, 600)]
    _fixed(monkeypatch, points)
    plan = [(None, 0.0), (None, 0.0), ("shop", 1.0 + 1.5 * 0.03), (None, 0.0)]
    s = Planned(1366, 697, plan=plan, read_cost=0.03)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "check-bound")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1 and s.on_the_view() == []
    assert LEFT_OPEN_LINE in g.lines
    assert _held_spots(g, points) == [(812, 637), (1255, 853)]


@pytest.mark.parametrize(
    "delay,held",
    [(1.5, [(1534, 123), (1440, 140)]), (2.0, [(1534, 123), (1440, 140)]), (2.5, [(1440, 140)])],
)
def test_the_points_held_with_a_late_screen_are_those_it_may_be_of(
    monkeypatch, tmp_path, delay, held
):
    """The third point's shop, `delay` s late, is seen by the wait before the north point: the
    points held with it are those clicked less than LATE_MS before the last read that showed
    nothing (a screen of a point clicked earlier would have shown at that read), not those
    clicked less than LATE_MS before the third (the first point was held too, the second at
    2.5 s; review of 2026-12-15, third round). At 2.0 s the second, clicked 2.75 s before that
    read, is held: the bound is LATE_MS, not less (fourth round)."""
    points = [(1608, 119), (1534, 123), (1440, 140), (1207, 32)]
    s, g, r = _late_shop(monkeypatch, tmp_path, "bound", points, 2, delay)
    assert r is True and s.faults == [] and s.views == s.view_closed == 1
    assert _held_spots(g, points) == held


@pytest.mark.parametrize("close_after", [0.0, 3.2, 3.4, 3.5])
def test_a_start_popup_that_goes_at_the_last_read_of_the_wait_is_counted(
    monkeypatch, tmp_path, close_after
):
    """The start popup goes `close_after` s after its Start, up to the last read of the wait
    for it (START_TAP_MS, then GONE_POLLS reads GONE_POLL_MS apart): the mission is counted as
    started, not taken for a popup that stayed open (the wait's last read was not confirmed
    before; review of 2026-12-15, third round)."""
    s = SlowClose(1920, 1009, on="none", close_after=close_after)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    outcomes = []
    real = map_start._open_mission

    def spy(*a, **k):
        outcomes.append(real(*a, **k))
        return outcomes[-1]

    monkeypatch.setattr(map_start, "_open_mission", spy)
    g = _game(monkeypatch, tmp_path, s, "slow-go")
    map_start.map_start(g)
    assert s.started == 1 and s.faults == [] and map_start.STARTED in outcomes, outcomes
    assert "Mission Start: the popup stayed open after Start; closed" not in g.lines


@pytest.mark.parametrize("toast_h,colour", [(200, 243), (220, 43)])
def test_a_notification_at_the_top_right_of_a_small_window_is_waited_out(
    monkeypatch, tmp_path, toast_h, colour
):
    """A window of 1280x720 at 175 % display scaling: a notification at its top right (637 px
    wide, 21 px from the corner, light or dark) covers the strip and enough of the centre to
    read as a view over the map. It is waited out (NOTE_POLLS reads), nothing held or tapped:
    it was taken for a view with no X read, the spot held and the map section stopped (review
    of 2026-12-15, third round)."""
    s = ToastScene(1280, 720, toast_h=toast_h, toast_w=637, margin=21, top=True, colour=colour)
    base, toasted = _toasted(s)
    assert map_close.over_map(base, base, toasted)
    s.idle = 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "top-right")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.toast_from is not None
    assert [e for e in s.events if e[0] == "screen"] == []
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines
    assert any("went by itself (a notification)" in line for line in g.lines), g.lines


@pytest.mark.parametrize("labels", [False, True])
@pytest.mark.parametrize("after", [0.0, 0.5, 0.95])
def test_a_notification_shown_6_5_s_is_waited_out_whenever_it_shows(
    monkeypatch, tmp_path, labels, after
):
    """The top-right notification of the 1280x720 window at 175 %, shown 6.5 s (a Windows
    toast's 5 s and its slides in and out) from `after` s after the map click, wherever that
    falls between the bot's reads: waited out, nothing held or tapped (NOTE_POLLS 16, the
    fewest that does, by about 0.2 s: 15 reads let one shown from just before the click's
    read stay past the wait; docs/MEASUREMENTS.md)."""
    s = ToastScene(
        1280, 720, toast_h=220, toast_w=637, margin=21, top=True, toast_after=after, life=6.5
    )
    s.idle = 2
    if labels:
        _find(monkeypatch, s, {0: [(800, 500)]})
    else:
        _fixed(monkeypatch, [(800, 500), (1300, 600)])
    g = _game(monkeypatch, tmp_path, s, "toast-6.5")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.toast_from is not None
    assert [e for e in s.events if e[0] == "screen"] == []
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines
    assert any("went by itself (a notification)" in line for line in g.lines), g.lines


@pytest.mark.xfail(
    strict=True, reason="BACKLOG residual: a notification in the look on a late popup"
)
@pytest.mark.parametrize("toast_h,top", [(640, False), (300, True)])
def test_a_notification_gone_from_the_look_on_a_late_popup(monkeypatch, tmp_path, toast_h, top):
    """The mirror of the late Start under a notification: the notification is over the strip
    when the look on the late popup is taken (just before the Start) and gone by the first
    check that the popup went. The strip then reads covered against that look for good: the
    mission is taken for another screen (held, not counted) and the map's own X is tapped
    (review of 2026-12-15, third round; a residual until a reference the notification cannot
    reach)."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = LateToast(1920, 1009, delay=3.5, toast_h=toast_h, top=top, on="click", toast_after=1.0)
    s.queue, s.idle = ["start"], 4
    g = _game(monkeypatch, tmp_path, s, "late-toast-pre")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1 and s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


class LateSlowClose(SlowClose, screens.LateScene):
    """A start popup that shows `delay` s after its click and goes `close_after` s after its
    Start; a notification `toast_after` s after the Start, for `life` s."""


@pytest.mark.parametrize(
    "close_after,toast_after,life",
    [(0.0, 0.1, 7.0), (3.4, 3.45, 5.0)],
)
def test_a_longer_notification_after_a_late_start_is_waited_out(
    monkeypatch, tmp_path, close_after, toast_after, life
):
    """The late Start (no look of the map before its click) under a notification 0.63 of the
    client's height: one of 7 s (Windows' next setting) from just after the Start, or a 5 s one
    that slides in as the popup goes, at the last read of the wait for it: waited out, the
    mission counted, nothing held, the map's own X not tapped."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = LateSlowClose(
        1920,
        1009,
        delay=3.5,
        toast_h=640,
        on="start",
        toast_after=toast_after,
        life=life,
        close_after=close_after,
    )
    s.queue, s.idle = ["start"], 4
    g = _game(monkeypatch, tmp_path, s, "late-long-toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1 and s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


class TimedLateView(LateView):
    """LateView, every press kept with its time (s since the bench's start), the popup open
    under it and where it came from; every read of the client costs `read_cost` virtual s."""

    def __init__(self, *a, read_cost: float = 0.0, **k):
        super().__init__(*a, **k)
        self.read_cost = read_cost
        self.times: list[tuple[float, str | None, str | None]] = []

    def on_read(self) -> None:
        super().on_read()
        self.clock.t += self.read_cost

    def press(self, x: int, y: int) -> None:
        self.tick()
        self.times.append((round(self.now() - T0, 3), self.popup, self.source))
        super().press(x, y)

    def first(self, popup: str, source: str | None = None) -> float:
        """The time of the first press on `popup` from `source` (None: a tap on the screen)."""
        return next(t for t, p, src in self.times if p == popup and src == source)


# the waits after a Start: for a popup that shows (START_TAP_MS, then GONE_POLLS reads), and a
# read of a view, which shows no panel (GONE_POLL_MS, and the read that confirms it)
START_WAIT_S = (map_start.START_TAP_MS + map_close.GONE_POLLS * map_close.GONE_POLL_MS) / 1000
VIEW_READ_S = (map_close.GONE_POLL_MS + map_close.gems.CONFIRM_MS) / 1000


@pytest.mark.parametrize("before", [False, True])
def test_the_shop_a_start_opens_is_closed_after_one_wait_for_a_notification(
    monkeypatch, tmp_path, before
):
    """The Start opens the shop: closed by its X after the wait for the popup to go and one
    wait for a notification (NOTE_POLLS), whether the look of the map before the click is
    known (the labels) or not (the fixed list's late north point), not after two."""
    if before:
        s = TimedLateView(1920, 1009, delay=0.0, start_opens=True)
        _find(monkeypatch, s, {0: [(800, 500)]})
    else:
        _fixed(monkeypatch, [(1300, 60), (1300, 600)])
        s = TimedLateView(1920, 1009, delay=3.5, start_opens=True)
    s.queue, s.idle = ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "start-shop")
    map_start.map_start(g)
    assert s.faults == [] and s.views == s.view_closed == 1
    # the wait for the popup to go, then one for a notification, each read confirmed: 13.0 s
    # on the bench, the figure in docs/MEASUREMENTS.md (NOTE_POLLS more: 19.4)
    waits = (map_close.GONE_POLLS + map_start.NOTE_POLLS) * VIEW_READ_S
    took = s.first("shop") - s.first("start")
    assert waits < took < 14.0, took


def test_a_late_start_popup_that_stays_gets_its_close_try_after_one_wait(monkeypatch, tmp_path):
    """The late start popup (no look of the map before its click) takes no Start: it is
    closed after the wait for it to go, not after a wait for a notification too (only a
    popup that went is waited on: the strip then tells a view)."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = TimedLateView(1920, 1009, delay=3.5)
    s.queue, s.idle, s.stuck = ["start"], 4, True
    g = _game(monkeypatch, tmp_path, s, "stuck")
    assert map_start.map_start(g) is False
    on_popup = [t for t, popup, source in s.times if popup == "start" and source is None]
    assert len(on_popup) >= 2 and on_popup[1] - on_popup[0] < START_WAIT_S + 2.0, on_popup


def test_a_late_view_with_no_x_seen_at_the_probe_stops_the_map(monkeypatch, tmp_path):
    """The shop opens 3.5 s after the click, past its wait, with no X read: the troops' probe
    misses on it and the check made then sees it; nothing is tapped on it, the spot is held
    and the map section stops."""
    s = TimedLateView(1920, 1009, delay=3.5, no_x=True)
    s.queue, s.idle = ["shop"], 2
    _find(monkeypatch, s, {0: [SPOT]})
    g = _game(monkeypatch, tmp_path, s, "late-no-x")
    assert map_start.map_start(g) is False
    assert map_close.VIEW_STUCK_LINE in g.lines
    assert s.faults == [] and s.popup == "shop" and s.clicks_on("shop") == []
    assert MapState.load(g.map_state_path).is_held("spot", *SPOT, g.wall_time())


@pytest.mark.parametrize("read_cost,delay", [(0.05, 2.6), (0.1, 2.9)])
def test_the_point_two_clicks_back_is_held_at_the_games_pace(
    monkeypatch, tmp_path, read_cost, delay
):
    """Reads that take 50 or 100 ms (the game's take 15..35): the first point's shop, 2.6 or
    2.9 s late, is read after the third click; all three points are held (the first was
    clicked less than LATE_MS before the last read that showed nothing)."""
    points = [(1255, 853), (1300, 600), (1424, 777)]
    _fixed(monkeypatch, points)
    s = TimedLateView(1920, 1009, delay=delay, read_cost=read_cost)
    s.queue, s.idle = ["shop"], 2
    g = _game(monkeypatch, tmp_path, s, f"pace-{read_cost}")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert _held_spots(g, points) == points


def test_a_point_whose_popup_was_closed_leaves_the_run(monkeypatch, tmp_path):
    """The first point opens a popup in progress (closed by its X), the second the shop: the
    first came to something, so it is not held with the second."""
    points = [(780, 845), (812, 637)]
    _fixed(monkeypatch, points)
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = ["paid", "shop"], 4
    g = _game(monkeypatch, tmp_path, s, "closed")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.views == s.view_closed == 1
    assert _held_spots(g, points) == [(812, 637)]


def test_the_run_ends_at_a_point_that_came_to_something(monkeypatch, tmp_path):
    """Fast timing: the first point shows nothing, the second a popup in progress (closed), the
    third the shop: the run starts again after the second, so the third alone is held."""
    points = [(780, 845), (812, 637), (1255, 853)]
    _fixed(monkeypatch, points)
    s = TimedLateView(1920, 1009, delay=0.0)
    s.queue, s.idle = [None, "paid", "shop"], 4
    g = _game(monkeypatch, tmp_path, s, "keep", timing="fast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.views == s.view_closed == 1
    assert _held_spots(g, points) == [(1255, 853)]


def test_a_late_shop_seen_before_a_north_point_holds_the_run(monkeypatch, tmp_path):
    """The first point's shop shows 2.5 s late, after the second click (taken by nothing): the
    wait before the north point sees it, and both points it may be of are held."""
    points = [(1255, 853), (1300, 600), (1533, 98)]
    _fixed(monkeypatch, points)
    s = TimedLateView(1920, 1009, delay=2.5)
    s.queue, s.idle = ["shop"], 2
    g = _game(monkeypatch, tmp_path, s, "north-run")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1 and s.early
    assert LEFT_OPEN_LINE in g.lines
    assert _held_spots(g, points) == points[:2]


def test_a_590_px_notification_on_the_bench_is_no_view():
    """A stack at the bottom right 590 px tall at 1920x1009 (0.58 of the client's height):
    the strip's top rows still show the map."""
    base, toasted = _toasted(ToastScene(1920, 1009, toast_h=590))
    assert not map_close.covered(base, toasted)


@pytest.mark.parametrize("first_row", [12, 13, 15])
def test_a_notification_over_a_strip_of_open_sea_is_no_view(first_row):
    """A map whose strip shows open sea (G8N62Y's captures: BGR 143, 69, 17, the top rows'
    levels 0.4 apart) under a notification over the strip's rows `first_row`.. (456, 417, 339
    px tall at 1920x1017): the strip's top rows stay flat and unmoved, so the flat strip's
    pattern rule does not apply: no view."""
    cols = map_close.LOOK_GRID[1]
    sea = LOOKS[MAPS[0]].copy()
    noise = np.random.default_rng(7).normal(0.0, 0.4, sea[:, cols:].shape)
    sea[:, cols:] = np.array([143.0, 69.0, 17.0], np.float32) + noise.astype(np.float32)
    toasted = sea.copy()
    toasted[first_row:, cols:] = 43.0
    assert not map_close.covered(sea, toasted)


# --- the fourth review of 2026-12-15: the check before a click, the probe, the waits ---------
STARTED_LINE = "Map: 1 mission(s) started, looking for the ones they hid"


def _seen_at_the_look(monkeypatch, tmp_path, labels, queue, no_x=False, idle=None):
    """SecondRead with the first click's popup shown at the look of the map taken just before
    the second click (the last of the bot's reads between them), and the run where it never
    shows, for the clicks' order: (that run, (scene, game, map_start's result), the points)."""
    points = [(800, 500), (1100, 600)] if labels else [(780, 845), (812, 637), (1255, 853)]

    def run(nth, name, no_x):
        s = SecondRead(1920, 1009, nth=nth, no_x=no_x)
        s.queue = list(queue)
        s.idle = (4 if labels else 2) if idle is None else idle
        if labels:
            _find(monkeypatch, s, {0: list(points)})
        else:
            _fixed(monkeypatch, points)
        g = _game(monkeypatch, tmp_path, s, name)
        return s, g, map_start.map_start(g)

    probe, _g, _r = run(10**6, "probe", False)
    first, second = probe.click_reads[:2]
    return probe, run(second - first, "look", no_x), points


@pytest.mark.parametrize("labels", [False, True])
def test_a_shop_with_no_x_seen_at_the_look_before_the_next_click_stops_the_map(
    monkeypatch, tmp_path, labels
):
    """The first click's shop, with no X read, shows at the look taken just before the next
    click: read against the look before the first click, nothing tapped on it, that click's
    spot held and the map section stopped; the next click is not made on it (review of
    2026-12-15, fourth round)."""
    _probe, (s, g, r), points = _seen_at_the_look(monkeypatch, tmp_path, labels, ["shop"], True)
    assert r is False and map_close.VIEW_STUCK_LINE in g.lines
    assert s.faults == [] and s.popup == "shop" and s.clicks_on("shop") == []
    assert len(_map_clicks(s)) == 1
    assert MapState.load(g.map_state_path).is_held("spot", *points[0], g.wall_time())


def test_the_point_whose_look_shows_a_screen_is_clicked_after_it(monkeypatch, tmp_path):
    """The fixed list: the first point's shop shows at the look taken just before the second
    point's click: closed by its X, the first point held, then the second point clicked in its
    turn on a look taken again (it waited for the second round, and in the second round for
    the next visit; review of 2026-12-15, fourth round)."""
    probe, (s, g, r), points = _seen_at_the_look(monkeypatch, tmp_path, False, ["shop"])
    order = [(x, y) for _src, x, y, _p in _map_clicks(probe)][:3]
    clicks = [(x, y) for _src, x, y, _p in _map_clicks(s)]
    assert r is True and s.faults == [] and s.views == s.view_closed == 1
    assert LEFT_OPEN_LINE in g.lines
    assert clicks[:3] == order, clicks
    assert _held_spots(g, points) == [points[0]]


@pytest.mark.parametrize("queue,idle", [(["paid"], 2), (["start"], 4)])
def test_the_point_whose_look_shows_a_popup_is_clicked_after_it(monkeypatch, tmp_path, queue, idle):
    """The fixed list: the first point's popup shows at the look taken just before the second
    point's click, a mission in progress (closed by its X) or a start popup (started, troops
    left): the second point is clicked in its turn on a look taken again, as after a screen
    (review of 2026-12-15, fifth round)."""
    probe, (s, g, r), points = _seen_at_the_look(monkeypatch, tmp_path, False, queue, idle=idle)
    order = [(x, y) for _src, x, y, _p in _map_clicks(probe)][:3]
    clicks = [(x, y) for _src, x, y, _p in _map_clicks(s)]
    assert r is True and s.faults == [] and s.started == (1 if queue == ["start"] else 0)
    assert clicks[:3] == order, clicks
    assert _held_spots(g, points) == []


def test_a_start_at_the_look_that_takes_the_last_troops_ends_the_list(monkeypatch, tmp_path):
    """The fixed list: the first point's start popup shows at the look taken just before the
    second point's click and its start takes the last idle troops: the search ends there,
    the second point not clicked (review of 2026-12-15, fifth round)."""
    _probe, (s, g, r), _points = _seen_at_the_look(monkeypatch, tmp_path, False, ["start"])
    assert r is True and s.faults == [] and s.started == 1
    assert len(_map_clicks(s)) == 1, _map_clicks(s)
    assert "Troop Check: No idle troops found - ending mission search" in g.lines


def test_a_start_popup_seen_at_the_look_before_the_next_click_is_counted(monkeypatch, tmp_path):
    """Labels: the first click's start popup shows at the look taken just before the next
    click: started there, and counted (the search goes on for the missions it hid)."""
    _probe, (s, g, r), _points = _seen_at_the_look(monkeypatch, tmp_path, True, ["start"])
    assert r is True and s.faults == [] and s.started == 1
    assert STARTED_LINE in g.lines, g.lines


class ShopAtRead(screens.ViewScene):
    """Map click number `at` (from 0) opens the shop at the bot's `nth` read after it; a click
    at the screen point `start_at` opens a start popup (once). `clicks`: the map clicks."""

    def __init__(self, *a, at: int | None = None, nth: int = 3, start_at=None, **k):
        super().__init__(*a, **k)
        self.at, self.nth, self.start_at = at, nth, start_at
        self.clicks: list[tuple[int, int]] = []
        self.armed: int | None = None

    def press(self, x, y):
        if self.source == "map" and self.popup is None:
            self.clicks.append((x, y))
            self.events.append(("map", x, y, None))
            if len(self.clicks) - 1 == self.at:
                self.armed = self.nth
            elif (x, y) == self.start_at:
                self.start_at = None
                self._open("start")
            return
        super().press(x, y)

    def on_read(self):
        if self.armed is not None:
            self.armed -= 1
            if self.armed <= 0:
                self.armed = None
                if self.popup is None:
                    self._open(self.VIEW)


def test_a_south_point_whose_check_saw_a_late_screen_is_clicked_after_it(monkeypatch, tmp_path):
    """The fixed list's second round, its second point skipped in the first (in memory from an
    earlier visit): the first point's shop shows at the look taken just before the second
    point's click. The shop is closed by its X and the second point clicked after it (no round
    comes after the second): its mission starts in this visit, as with the labels (review of
    2026-12-15, fourth round)."""
    points = [(780, 845), (812, 637), (1255, 853)]
    _fixed(monkeypatch, points)
    dry = ShopAtRead(1366, 697)
    dry.idle = 2
    assert map_start.map_start(_game(monkeypatch, tmp_path, dry, "dry")) is True
    second = dry.clicks[1]
    s = ShopAtRead(1366, 697, at=2, nth=3, start_at=second)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "second-round")
    state = MapState.load(g.map_state_path)
    state.session_start, state.clicked_points = ahk_now(), MapState.coord_id(*points[1])
    state.save()
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.views == s.view_closed == 1
    assert s.started == 1 and s.clicks.count(second) == 1
    assert _held_spots(g, points) == [points[0], points[2]]


class ShopAtProbe(Planned):
    """Planned, the shop opening at the first troops' probe after the `at`th map click: the
    click's read (1 s after it) showed nothing, the probe follows it by a read's processing."""

    def __init__(self, *a, at: int = 2, **k):
        super().__init__(*a, **k)
        self.at, self.fired = at, False

    def troops_shown(self) -> bool:
        if not self.fired and len(self.map_clicks) == self.at and self.popup is None:
            self.fired = True
            self._open(self.VIEW)
        return super().troops_shown()


def test_a_shop_that_hides_the_probe_is_closed_and_the_list_goes_on(monkeypatch, tmp_path):
    """The second point's shop shows at the troops' probe that follows its read: the probe
    misses on it. The wait made then sees it, closes it by its X and holds that point, and
    the list goes on with the troops idle again: the third and fourth points are clicked
    (the search ended with the shop open before; review of 2026-12-15, fourth round)."""
    points = [(780, 845), (812, 637), (1255, 853), (1300, 600)]
    _fixed(monkeypatch, points)
    s = ShopAtProbe(1366, 697, at=2, read_cost=0.03)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "probe-shop")
    assert map_start.map_start(g) is True
    assert s.fired and s.faults == [] and s.popup is None
    assert s.views == s.view_closed == 1 and s.on_the_view() == []
    assert (812, 637) in _held_spots(g, points)
    assert len(s.map_clicks) >= 4, s.map_clicks  # the third and fourth points clicked after
    assert "Troop Check: No idle troops found - ending mission search" not in g.lines


@pytest.mark.parametrize("delay", [1.2, 2.9])
def test_a_late_shop_with_no_x_after_a_probe_miss_stops_the_map(monkeypatch, tmp_path, delay):
    """The fixed list: the troops' probe misses after a click whose shop opens `delay` s late
    with no X read: nothing tapped on it, its point held, the map section stopped (not a search
    that ends with the shop open under map_redeem's next tap; review of 2026-12-15, fourth
    round)."""
    points = [(1255, 853), (1300, 600), (1424, 777)]
    _fixed(monkeypatch, points)
    s = ProbeMiss(1366, 697, plan=[(None, 0.0), ("shop", delay)], read_cost=0.03, no_x=True)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "probe-miss-no-x")
    assert map_start.map_start(g) is False
    assert map_close.VIEW_STUCK_LINE in g.lines
    assert s.faults == [] and s.popup == "shop" and s.clicks_on("shop") == []
    assert (1300, 600) in _held_spots(g, points)


@pytest.mark.parametrize("delay", [1.2, 2.9])
def test_the_last_clicks_late_shop_with_no_x_stops_the_map(monkeypatch, tmp_path, delay):
    """The fixed list's last click opens the shop `delay` s late with no X read: the wait at
    the list's end sees it, nothing tapped on it, its point held, the map section stopped
    (review of 2026-12-15, fourth round)."""
    points = [(1255, 853), (1300, 600)]
    _fixed(monkeypatch, points)
    s = Planned(1366, 697, plan=[(None, 0.0)] * 3 + [("shop", delay)], read_cost=0.03, no_x=True)
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "last-no-x")
    assert map_start.map_start(g) is False
    assert map_close.VIEW_STUCK_LINE in g.lines
    assert s.faults == [] and s.popup == "shop" and s.clicks_on("shop") == []
    assert (1300, 600) in _held_spots(g, points)


class ToastAtRead(ToastScene):
    """ToastScene, the notification shown from the bot's `nth` read after the first map click
    (3 in the fixed list: the look taken just before the next click, after the check before
    it). `click_reads`: the bot's reads made before each map click."""

    def __init__(self, *a, nth: int = 3, **k):
        super().__init__(*a, on="none", **k)
        self.nth, self.left = nth, None
        self.click_reads: list[int] = []

    def press(self, x, y):
        if self.source == "map":
            self.click_reads.append(self.reads)
            if len(self.click_reads) == 1:
                self.left = self.nth
        super().press(x, y)

    def on_read(self):
        super().on_read()
        if self.left is not None:
            self.left -= 1
            if self.left <= 0:
                self.toast_from, self.left = self.now(), None


@pytest.mark.parametrize("labels", [False, True])
@pytest.mark.parametrize("life", [3.0, 6.5])
def test_a_notification_at_any_read_before_the_next_click_is_waited_out(
    monkeypatch, tmp_path, labels, life
):
    """The top-right notification of the 1280x720 window at 175 % shows from any of the bot's
    reads between the first map click and the next, the look taken just before the next click
    included (the check before it sees it change): waited out, the look taken again before the
    click, nothing held or tapped, the map section goes on (review of 2026-12-15, fourth
    round)."""
    points = [(800, 500), (1100, 600)] if labels else [(780, 845), (812, 637), (1255, 853)]

    def run(nth, name):
        s = ToastAtRead(
            1280, 720, nth=nth, toast_h=220, toast_w=637, margin=21, top=True, life=life
        )
        s.idle = 2
        if labels:
            _find(monkeypatch, s, {0: list(points)})
        else:
            _fixed(monkeypatch, points)
        g = _game(monkeypatch, tmp_path, s, name)
        return s, g, map_start.map_start(g)

    probe, _g, _r = run(10**6, "probe")  # the notification never shows: the reads between
    first, second = probe.click_reads[:2]
    assert second - first >= 3
    base, toasted = _toasted(probe)
    assert map_close.over_map(base, base, toasted)
    for nth in range(1, second - first + 1):
        s, g, r = run(nth, f"nth-{nth}")
        assert r is True and s.faults == [], (nth, s.faults, g.lines)
        assert s.toast_from is not None, nth
        assert [e for e in s.events if e[0] == "screen"] == [], nth
        assert MapState.load(g.map_state_path).held == "", nth
        assert not any("another screen" in line for line in g.lines), (nth, g.lines)
        assert len(s.click_reads) >= 2, nth  # the next point clicked


def test_a_notification_that_outlasts_the_starts_wait_is_waited_out_and_counted(
    monkeypatch, tmp_path
):
    """Labels at 1280x720 at 175 %: the Start, then the top-right notification for 8 s, which
    outlasts the wait for the popup to go and goes within the wait for a notification: the
    mission counted (the search goes on for the missions it hid), nothing held or tapped
    (review of 2026-12-15, fourth round)."""
    s = ToastScene(
        1280,
        720,
        toast_h=220,
        toast_w=637,
        margin=21,
        top=True,
        on="start",
        toast_after=0.1,
        life=8.0,
    )
    s.queue, s.idle = ["start"], 4
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "start-toast-8s")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1
    assert MapState.load(g.map_state_path).held == ""
    assert any("went by itself (a notification)" in line for line in g.lines), g.lines
    assert STARTED_LINE in g.lines, g.lines


class Dim(screens.Scene):
    """A map click (queue "dim") opens a popup that dims the whole map (the Squad popup: out =
    0.5 in); a tap inside its frame (628..1292 x 40..502 at 1920x1009) is a fault, one outside
    it closes it."""

    FRAME = (628, 40, 1292, 502)

    def client_image(self, popup):
        if popup != "dim":
            return super().client_image(popup)
        base = super().client_image(None)
        return screens._cached(self._key("dim"), lambda: (base // 2).astype(np.uint8))

    def press(self, x, y):
        if self.popup != "dim":
            return super().press(x, y)
        self.tick()
        source = self.source or "screen"
        self.events.append((source, x, y, "dim"))
        x1, y1, x2, y2 = self.FRAME
        if source != "screen":
            self.faults.append(f"{source} click under the dim at ({x}, {y})")
        elif x1 <= x <= x2 and y1 <= y <= y2:
            self.faults.append(f"a tap on the dimming popup's frame at ({x}, {y})")
        else:
            self.closed_out += 1
            self._open(None)


class DimToast(ToastScene, Dim):
    """The dimming popup under a notification (ToastScene)."""


@pytest.mark.parametrize(
    "toast_h,top,colour", [(640, False, 43), (240, False, 243), (120, True, 243)]
)
def test_a_dim_under_a_notification_that_goes_is_closed_beside_its_spot_held(
    monkeypatch, tmp_path, toast_h, top, colour
):
    """A popup that dims the map under a notification over the strip reads as a view; the
    notification (5 s) goes within the wait for one, the dim stays: its spot held, then, the
    strip no longer covered, it is tapped beside, outside its frame, as with no notification
    (review of 2026-12-15, fourth round)."""
    s = DimToast(1920, 1009, toast_h=toast_h, top=top, colour=colour, life=5.0)
    base, dim = map_close.look_of(s.client_image(None)), map_close.look_of(s.client_image("dim"))
    assert map_close.changed(base, dim) and not map_close.covered(base, dim)
    s.toast_from = s.now()
    assert map_close.over_map(base, base, map_close.look_of(s.client_image("dim")))
    s.toast_from = None
    s.queue, s.idle = ["dim"], 2
    _find(monkeypatch, s, {0: [(1200, 160)]})
    g = _game(monkeypatch, tmp_path, s, "dim-toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.popup is None and s.closed_out == 1, s.faults
    taps = [(x, y) for src, x, y, p in s.events if src == "screen" and p == "dim"]
    assert taps == [map_close.beside(g)], taps
    assert MapState.load(g.map_state_path).is_held("spot", 1200, 160, g.wall_time())


@pytest.mark.parametrize("labels", [False, True])
@pytest.mark.parametrize("delay", [1.5, 2.5])
def test_a_late_popup_that_shows_during_the_wait_for_a_notification_is_the_clicks(
    monkeypatch, tmp_path, labels, delay
):
    """The top-right notification of the 1280x720 window at 175 % shows 0.3 s after the map
    click and reads as a view with it; the click's start popup opens `delay` s late, during
    the wait for the notification to go. It is the click's own: started, nothing held. It was
    taken for a view that stays (no X read): the spot held 6 h, the map section stopped with
    the popup open (review of 2026-12-15, fourth round)."""
    s = LateToast(1280, 720, delay=delay, toast_h=220, toast_w=637, margin=21, top=True, on="click")
    base, toasted = _toasted(s)
    assert map_close.over_map(base, base, toasted)
    s.queue, s.idle = ["start"], 2
    if labels:
        _find(monkeypatch, s, {0: [(800, 500)]})
    else:
        _fixed(monkeypatch, [(800, 500), (1300, 600)])
    g = _game(monkeypatch, tmp_path, s, "late-under-toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1 and s.popup is None
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines
    assert any("a mission popup showed after" in line for line in g.lines), g.lines


@pytest.mark.parametrize("delay", [0.0, 1.5])
def test_a_start_popup_read_in_the_wait_for_a_notification_is_started(monkeypatch, tmp_path, delay):
    """A stack of notifications 440 px tall at the bottom right of a 1280x720 window at 150 %
    slides over the strip and the band 0.3 s after a mission click whose start popup shows on
    time (unread under the stack) or 1.5 s late: the read after the click takes it for a view,
    and the wait for a notification reads the popup once the stack has gone. The popup is the
    click's own: started, nothing held (it was closed unstarted, its spot held 6 h; review of
    2026-12-15, fourth round)."""
    kw = {"toast_h": 440, "toast_w": 546, "margin": 18, "life": 5.0}
    s = LateToast(1280, 720, delay=delay, **kw) if delay else ToastScene(1280, 720, **kw)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "popup-in-wait")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == 1 and s.toast_from is not None
    assert MapState.load(g.map_state_path).held == ""


@pytest.mark.parametrize("labels", [False, True])
def test_a_late_popup_in_progress_read_in_the_wait_is_closed_by_its_x(
    monkeypatch, tmp_path, labels
):
    """A stack of notifications 440 px tall at the bottom right of a 1280x720 window at 150 %
    slides over the strip 0.3 s after a mission click whose popup, a mission in progress,
    opens 1.5 s late: the read after the click takes it for a view, the wait for a
    notification reads the popup. It is the click's own: closed by its X, nothing held (it
    was taken for a view: its spot held 6 h, the popup tapped beside; review of 2026-12-15,
    fifth round)."""
    s = LateToast(1280, 720, delay=1.5, toast_h=440, toast_w=546, margin=18, life=5.0)
    s.queue, s.idle = ["paid"], 2
    if labels:
        _find(monkeypatch, s, {0: [(800, 500)]})
    else:
        _fixed(monkeypatch, [(800, 500), (1300, 600)])
    g = _game(monkeypatch, tmp_path, s, "paid-in-wait")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.closed_out == 0 and s.popup is None
    assert MapState.load(g.map_state_path).held == ""
    assert any("a mission popup showed after" in line for line in g.lines), g.lines


def test_the_handoff_is_made_once_after_a_click_never_after_a_start(monkeypatch):
    """A mission popup read at the end of the wait for a notification goes back to
    _open_mission once, after a click only, with what holds the click's point: after a
    Start, or in the call it hands to, the screen is held and closed as a view (review of
    2026-12-15, fifth round)."""
    calls, held = [], []
    popup = Popup(kind=map_start.START)
    monkeypatch.setattr(map_start, "wait_gone", lambda g, *a, **k: (False, popup))

    def nested(g, before, what, on_other=None, popup_late=True):
        calls.append((on_other, popup_late))
        return map_start.CLOSED

    def on_other(kind):
        held.append(kind)
        return "held"

    monkeypatch.setattr(map_start, "_open_mission", nested)
    monkeypatch.setattr(map_start, "close_view", lambda *a, **k: True)
    g = SimpleNamespace(status=lambda line: None, now=lambda: 0.0, sleep=lambda ms: None)
    look = np.zeros((2, 2, 3), np.float32)
    click, start = map_start.CLICK, map_start.START_PRESS
    assert map_start._other_screen(g, look, look, "x", on_other, click) == map_start.CLOSED
    assert calls == [(on_other, False)] and held == []
    calls.clear()
    assert map_start._other_screen(g, look, look, "x", on_other, click, False) == map_start.OTHER
    assert map_start._other_screen(g, look, look, "x", on_other, start) == map_start.OTHER
    assert calls == [] and held == [click, start]


@pytest.mark.parametrize("unwritable", [False, True])
@pytest.mark.parametrize("stop", [True, False])
def test_a_view_waited_on_is_held_when_the_wait_is_cut_short(
    monkeypatch, tmp_path, stop, unwritable
):
    """The shop a click opened is being waited on for a notification (NOTE_POLLS) when the user
    presses Stop or the mouse guard's pause starts a new cycle: its spot is held all the same,
    and said, so the next visit does not open it again (it was held only after the wait;
    review of 2026-12-15, fourth round); a hold that cannot be written lets the cut through
    (sixth round)."""
    s = screens.ViewScene(1920, 1009)
    s.queue, s.idle = ["shop"], 2
    _find(monkeypatch, s, {0: [SPOT]})
    g = _game(monkeypatch, tmp_path, s, "cut-short")

    def save(self):
        raise PermissionError(13, "locked", self.path)

    def guard(game):
        if s.popup == "shop" and s.now() >= T0 + 3.0:
            if unwritable:
                monkeypatch.setattr(MapState, "save", save)
            if stop:
                game.stop_event.set()
            else:
                raise UserInterrupted("restart")

    g.guard_check = guard
    with pytest.raises(BotStopped if stop else UserInterrupted):
        map_start.map_start(g)
    if not unwritable:
        assert MapState.load(g.map_state_path).is_held("spot", *SPOT, g.wall_time())
        assert "Map: cut short; " + SPOT_LINE[len("Map: ") :] in g.lines, g.lines


@pytest.mark.xfail(
    strict=True, reason="BACKLOG residual: a notification in the look before a pass's first click"
)
@pytest.mark.parametrize("queue", [[], ["start"]])
def test_a_notification_gone_from_the_look_before_a_click(monkeypatch, tmp_path, queue):
    """The top-right notification of the 1280x720 window at 175 % is in the look taken before
    the visit's first click and goes 0.5 s after it: the strip never reads as before again,
    and after the wait for a notification the screen is taken for a view (the spot held 6 h,
    no X read: the map section stops; after a Start, the mission not counted, two taps
    beside on the map, then the map search stopped). As before this change (it was taken for
    a view at once); a residual until a reference no notification reaches (review of
    2026-12-15, fourth round)."""
    s = ToastScene(1280, 720, toast_h=220, toast_w=637, margin=21, top=True, life=3.5)
    s.queue, s.idle = list(queue), 4
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "toast-in-look")
    s.toast_from = s.now() - 3.0
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.started == len(queue)
    assert (STARTED_LINE in g.lines) == bool(queue), g.lines  # the bot counted it
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


@pytest.mark.xfail(
    strict=True,
    reason="BACKLOG residual: a notification in the fixed list's looks, gone at its end",
)
def test_a_notification_gone_in_the_wait_that_ends_the_fixed_list(monkeypatch, tmp_path):
    """A stack of notifications 440 px tall at the bottom right of a 1366x697 window at 150 %
    is in every look of the fixed list and goes 2 s after its last click, within the wait that
    ends the list (LATE_MS): read as that click's screen, the last points held 6 h and the
    map's own X tapped (the window was up to 1.0 s after the click before that wait; review
    of 2026-12-15, fourth round)."""
    _fixed(monkeypatch, [(780, 845), (1300, 600)])
    s = ToastScene(1366, 697, toast_h=440, toast_w=546, margin=18, on="none")
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "toast-fixed-end")
    s.toast_from, s.life = s.now() - 3.0, 3.0 + 3.0 + 2.0  # gone 2 s after the click at 3 s
    assert map_start.map_start(g) is True
    assert s.faults == []
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


@pytest.mark.xfail(
    strict=True, reason="BACKLOG residual: a notification between a click and its Start"
)
def test_a_notification_that_slides_in_before_the_start_and_outlasts_its_wait(
    monkeypatch, tmp_path
):
    """The top-right notification of the 1280x720 window at 175 % slides in 0.3 s after the
    click, before the Start, and shows 9 s: in the look taken before the Start, still there
    when the popup has gone. The map does not read as before and no view reads over it: the
    started mission is taken for one that stayed (not counted, a tap beside on the map). A
    residual: the wait for a notification there too, when no view reads, would count it
    (review of 2026-12-15, fourth round)."""
    s = ToastScene(1280, 720, toast_h=220, toast_w=637, margin=21, top=True, life=9.0)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "toast-before-start")
    assert map_start.map_start(g) is True
    assert s.started == 1 and s.faults == [], s.faults
    assert not any("stayed open after Start" in line for line in g.lines), g.lines


@pytest.mark.xfail(
    strict=True, reason="BACKLOG residual: a notification over the popup outlasts the wait"
)
def test_a_popup_hidden_under_a_notification_that_outlasts_the_wait(monkeypatch, tmp_path):
    """A stack of notifications 440 px tall at the bottom right of a 1280x720 window at 150 %
    slides over the click's start popup 0.3 s after the click and shows 9 s, past the wait
    for a notification: the popup is never read, its X is read as the view's and tapped (the
    mission closed unstarted), the spot held 6 h (review of 2026-12-15, fourth round)."""
    s = ToastScene(1280, 720, toast_h=440, toast_w=546, margin=18, life=9.0)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "popup-under-stack")
    assert map_start.map_start(g) is True
    assert s.started == 1 and s.faults == []
    assert MapState.load(g.map_state_path).held == ""


@pytest.mark.xfail(strict=True, reason="BACKLOG residual: a popup's X under a notification")
@pytest.mark.parametrize("late,life", [(0.0, 5.0), (1.5, 6.0)])
def test_a_popup_in_progress_whose_x_a_notification_hides_is_closed_once_it_goes(
    monkeypatch, tmp_path, late, life
):
    """The top-right notification of the 1280x720 window at 175 % (from 0.3 s after the click)
    hides the X of the click's popup, a mission in progress, shown at once or 1.5 s late (read
    in the wait for a notification): nothing safe to tap while it covers the strip, so the map
    section stops at once, nothing tapped, where its going would let the X be tapped (review
    of 2026-12-15, fifth round; before this change it was tapped beside)."""
    kw = {"toast_h": 220, "toast_w": 637, "margin": 21, "top": True, "life": life}
    s = LateToast(1280, 720, delay=late, on="click", **kw) if late else ToastScene(1280, 720, **kw)
    s.queue, s.idle = ["paid"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "paid-x-under-toast")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.popup is None


@pytest.mark.xfail(strict=True, reason="BACKLOG residual: a stack that outlasts the close's wait")
@pytest.mark.parametrize("shape", [(1366, 697), (1280, 720)])
def test_a_popup_in_progress_closed_under_a_stack_that_outlasts_the_wait_after_its_x(
    monkeypatch, tmp_path, shape
):
    """A stack of notifications 440 px tall at the bottom right of a small window at 150 %
    slides over the strip and the band 0.3 s after a click whose popup, a mission in progress,
    shows at once, and stays 9 s: the popup is closed by its X, but the stack still covers the
    map at the end of the wait after that tap (about 5.5 s), read as a view: the map's own X is
    tapped (1366x697) or the map section stops, no X read (1280x720; review of 2026-12-15,
    fifth round)."""
    s = ToastScene(*shape, toast_h=440, toast_w=546, margin=18, life=9.0)
    s.queue, s.idle = ["paid"], 2
    if shape == (1366, 697):  # under DETECT_MIN_SCALE: the fixed list
        _fixed(monkeypatch, [(800, 500), (1300, 600)])
    else:
        _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "paid-long-stack")
    assert map_start.map_start(g) is True
    assert s.faults == [] and s.closed_x == 1 and s.popup is None


@pytest.mark.xfail(
    strict=True,
    reason="BACKLOG residual: a notification in every look since the pass's first, gone later",
)
@pytest.mark.parametrize("labels,life", [(True, 7.0), (False, 4.0)])
def test_a_notification_in_the_first_look_gone_after_a_later_click(
    monkeypatch, tmp_path, labels, life
):
    """The notification is in the look before the pass's first click and in the next ones (the
    check before a click sees no change), and goes after a later click: that click's read takes
    it for a view (the labels' second click, at 5 s; the fixed list's third, at 2 s), as after
    the first click (review of 2026-12-15, fifth round)."""
    if labels:
        s = ToastScene(1280, 720, toast_h=220, toast_w=637, margin=21, top=True, on="none")
        _find(monkeypatch, s, {0: [(800, 500), (1100, 600), (600, 400)]})
    else:
        s = ToastScene(1366, 697, toast_h=440, toast_w=546, margin=18, on="none")
        _fixed(monkeypatch, [(780, 845), (812, 637), (1255, 853), (1300, 600)])
    s.idle = 2
    g = _game(monkeypatch, tmp_path, s, "later-click")
    s.toast_from, s.life = s.now() - 1.0, life
    assert map_start.map_start(g) is True
    assert s.faults == []
    assert MapState.load(g.map_state_path).held == ""
    assert not any("another screen" in line for line in g.lines), g.lines


class HiddenAfterStart(ToastScene):
    """ToastScene, the notification shown `toast_after` s after the first press on a popup
    (its Start), drawn over the whole popup while it shows (a stack over its place)."""

    def __init__(self, *a, **k):
        super().__init__(*a, on="none", **k)

    def client_image(self, popup):
        return super().client_image(None if self._toast() else popup)

    def press(self, x, y):
        popup, source = self.popup, self.source
        super().press(x, y)
        if popup is not None and source is None and self.toast_from is None:
            self.toast_from = self.now() + self.toast_after


def test_a_popup_read_at_the_end_of_the_wait_after_a_start_is_not_read_again(monkeypatch, tmp_path):
    """A Start that takes no press, its popup hidden by a stack of notifications from 0.1 s
    after it, 8 s: the strip reads covered at the end of the Start's wait, and the popup reads
    again in the wait for a notification. Not a click's popup that opened late: its Start is
    not pressed again (the hand-off is for a click's popup only; review of 2026-12-15, fifth
    round)."""
    s = HiddenAfterStart(1280, 720, toast_h=440, toast_w=546, margin=18, toast_after=0.1, life=8.0)
    s.queue, s.idle = ["start-deaf"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "start-hidden")
    assert map_start.map_start(g) is True
    assert len(s.presses("dead", "start-deaf")) == 1
    assert not any("a mission popup showed after" in line for line in g.lines), g.lines


def test_a_popup_read_at_the_end_of_the_wait_is_read_again_once(monkeypatch, tmp_path):
    """The click's start popup shows in the wait for a notification but not in the reads after
    it (read_after's captures miss it), under the top-right notification of the 1280x720
    window at 175 % shown 60 s: read again once, then taken for a view (each hand-off costs a
    wait for a notification; review of 2026-12-15, fifth round)."""
    s = ToastScene(1280, 720, toast_h=220, toast_w=637, margin=21, top=True, life=60.0)
    hiding: list[bool] = []
    real = map_start.read_after

    def read_after(g, before):
        hiding.append(True)
        try:
            return real(g, before)
        finally:
            hiding.pop()

    drawn = s.client_image
    s.client_image = lambda popup: drawn(None if hiding else popup)
    monkeypatch.setattr(map_start, "read_after", read_after)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "read-again-once")
    map_start.map_start(g)
    assert sum("a mission popup showed after" in line for line in g.lines) == 1, g.lines
    assert MapState.load(g.map_state_path).is_held("spot", 800, 500, g.wall_time())


@pytest.mark.parametrize("before", [False, True])
@pytest.mark.parametrize("stop", [True, False])
def test_a_start_whose_wait_is_cut_short_holds_its_mission(monkeypatch, tmp_path, before, stop):
    """The Start opens the shop and the user presses Stop, or the mouse guard's pause starts a
    new cycle, 1 s after it shows, during the wait for the popup to go: the mission is held
    all the same, so the next visit does not press that Start again (it was held only in the
    wait for a notification of a Start with a look of the map from before its click; review
    of 2026-12-15, fifth round)."""
    if before:
        s = TimedLateView(1920, 1009, delay=0.0, start_opens=True)
        _find(monkeypatch, s, {0: [(800, 500)]})
        place = (800, 500)
    else:
        _fixed(monkeypatch, [(1300, 60), (1300, 600)])
        s = TimedLateView(1920, 1009, delay=3.5, start_opens=True)
        place = (1300, 60)
    s.queue, s.idle = ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "start-cut-short")
    shown = []

    def guard(game):
        if s.popup == "shop" and not shown:
            shown.append(s.now())
        if shown and s.now() >= shown[0] + 1.0:
            if stop:
                game.stop_event.set()
            else:
                raise UserInterrupted("restart")

    g.guard_check = guard
    with pytest.raises(BotStopped if stop else UserInterrupted):
        map_start.map_start(g)
    assert s.views == 1 and s.view_closed == 0
    assert MapState.load(g.map_state_path).is_held("mission", *place, g.wall_time())


@pytest.mark.parametrize("stop", [True, False])
def test_a_late_starts_view_is_held_when_its_wait_for_a_notification_is_cut(
    monkeypatch, tmp_path, stop
):
    """The fixed list's north popup shows 3.5 s late (no look before) and its Start opens the
    shop: a Stop or a new cycle in the Start's wait for a notification, 6 s after the shop
    shows, holds the mission all the same, as in _other_screen's wait (review of 2026-12-15,
    fifth round)."""
    _fixed(monkeypatch, [(1300, 60), (1300, 600)])
    s = TimedLateView(1920, 1009, delay=3.5, start_opens=True)
    s.queue, s.idle = ["start"], 2
    g = _game(monkeypatch, tmp_path, s, "cut-late-start")
    shown: list[float] = []

    def guard(game):
        if s.popup == "shop":
            shown.append(s.now())
            if s.now() >= shown[0] + 6.0:
                if stop:
                    game.stop_event.set()
                else:
                    raise UserInterrupted("restart")

    g.guard_check = guard
    with pytest.raises(BotStopped if stop else UserInterrupted):
        map_start.map_start(g)
    assert MapState.load(g.map_state_path).is_held("mission", 1300, 60, g.wall_time())


@pytest.mark.parametrize("stop", [True, False])
def test_a_view_is_held_before_it_is_closed(monkeypatch, tmp_path, stop):
    """The shop a Start opened outlasts the wait for a notification; a Stop or the mouse
    guard's new cycle while it is being closed (its X's hover) holds the mission all the same:
    the hold comes before close_view (review of 2026-12-15, sixth round), and it is said
    (seventh round)."""
    s = TimedLateView(1920, 1009, delay=0.0, start_opens=True)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "cut-in-close")
    real = map_start.close_view

    def guard(game):
        if stop:
            game.stop_event.set()
        else:
            raise UserInterrupted("restart")

    def close_view(*a, **k):
        g.guard_check = guard
        return real(*a, **k)

    monkeypatch.setattr(map_start, "close_view", close_view)
    with pytest.raises(BotStopped if stop else UserInterrupted):
        map_start.map_start(g)
    assert s.views == 1 and s.view_closed == 0
    assert MapState.load(g.map_state_path).is_held("mission", 800, 500, g.wall_time())
    assert "Map: that mission is left alone for 30 min" in g.lines, g.lines  # said too


@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("phase", ["hover", "wait_change"])
def test_a_start_cut_short_holds_its_mission_once_pressed_only(
    monkeypatch, tmp_path, phase, timing
):
    """A Stop in the settle right after the Start's press (START_TAP_MS: the shop it opened
    shows already) holds the mission as in the Start's wait; one in the hover before the
    press, the Start not pressed, holds nothing (review of 2026-12-15, sixth round)."""
    s = TimedLateView(1920, 1009, delay=0.0, start_opens=True)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "start-cut-" + phase, timing=timing)
    real, on = getattr(g, phase), "start" if phase == "hover" else "shop"

    def cut(*a, **k):
        if s.popup == on:
            g.stop_event.set()
        return real(*a, **k)

    monkeypatch.setattr(g, phase, cut)
    with pytest.raises(BotStopped):
        map_start.map_start(g)
    assert s.views == (phase == "wait_change")
    held = MapState.load(g.map_state_path).is_held("mission", 800, 500, g.wall_time())
    assert held is (phase == "wait_change")


@pytest.mark.parametrize("stop", [True, False])
def test_a_hold_that_cannot_be_written_after_a_cut_lets_the_cut_through(
    monkeypatch, tmp_path, stop
):
    """MapStartState.ini cannot be written (a sync tool, an antivirus) when the Start's wait is
    cut short: the Stop or the mouse guard's new cycle leaves map_start, not the write's error
    (the runner unwinds only those; review of 2026-12-15, sixth round)."""
    s = TimedLateView(1920, 1009, delay=0.0, start_opens=True)
    s.queue, s.idle = ["start"], 2
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "hold-unwritable")
    shown: list[float] = []

    def save(self):
        raise PermissionError(13, "locked", self.path)

    def guard(game):
        if s.popup == "shop" and not shown:
            shown.append(s.now())
        if shown and s.now() >= shown[0] + 1.0:
            monkeypatch.setattr(MapState, "save", save)
            if stop:
                game.stop_event.set()
            else:
                raise UserInterrupted("restart")

    g.guard_check = guard
    with pytest.raises(BotStopped if stop else UserInterrupted):
        map_start.map_start(g)


def test_a_hold_made_by_a_cut_is_said(monkeypatch, tmp_path):
    """A Start that starts its mission, its popup slow to go, and a Stop 1 s after it: the
    mission is held 30 min (harmless, it runs) and that is said (review of 2026-12-15, sixth
    round)."""
    s = SlowClose(1920, 1009, toast_h=160, on="none", close_after=3.4)
    s.queue, s.idle = ["start"], 4
    _find(monkeypatch, s, {0: [(800, 500)]})
    g = _game(monkeypatch, tmp_path, s, "cut-said")
    pressed: list[float] = []

    def guard(game):
        if s.started and not pressed:
            pressed.append(s.now())
        if pressed and s.now() >= pressed[0] + 1.0:
            game.stop_event.set()

    g.guard_check = guard
    with pytest.raises(BotStopped):
        map_start.map_start(g)
    assert "Map: cut short; that mission is left alone for 30 min" in g.lines, g.lines
